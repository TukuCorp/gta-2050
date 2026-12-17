# `Rscript /adapter/run.R run|version`, the adapter CLI contract in spec/README.md.
# Runs inside ghcr.io/tukucorp/gta-r-engines, which pins every package used here.

suppressPackageStartupMessages({
  library(dplyr)
  library(jsonlite)
})

RAW_RESULT <- "raw_result.json"
ERROR_LIMIT <- 4000

engine_version <- function() as.character(utils::packageVersion("r2dii.analysis"))

emit <- function(value) cat(toJSON(value, auto_unbox = TRUE, digits = NA, null = "null"), "\n")

chr <- readr::col_character()
num <- readr::col_double()
int <- readr::col_integer()

read <- function(path, ...) {
  readr::read_csv(path, col_types = readr::cols(..., .default = chr), progress = FALSE)
}

alignment <- function(inputs) {
  loanbook <- read(inputs$loanbook, loan_size_outstanding = num, loan_size_credit_limit = num)
  sizes <- loanbook$loan_size_outstanding
  if (anyNA(sizes) || any(sizes < 0) || sum(sizes) <= 0) {
    stop("every loan_size_outstanding must be a number of at least 0, and their total above 0")
  }
  abcd <- read(
    inputs$asset_level_production,
    year = int, production = num, emission_factor = num, is_ultimate_owner = readr::col_logical()
  )
  scenario <- read(inputs$scenario, year = int, tmsr = num, smsp = num)
  region_isos <- read(inputs$region_isos)
  target <- inputs$target_scenario
  if (!target %in% scenario$scenario) {
    stop(sprintf("target_scenario %s is not in the scenario file", target))
  }

  matched <- r2dii.match::match_name(loanbook, abcd) |>
    filter(score == 1) |>
    r2dii.match::prioritize()
  if (nrow(matched) == 0) stop("no loan matched a company in the asset-level production file")
  companies <- abcd |>
    distinct(company_id, name_company, sector) |>
    mutate(key = tolower(trimws(name_company))) |>
    select(company_id, key, sector)
  if (anyDuplicated(companies[c("key", "sector")])) {
    stop("two company_ids share a name and sector in the production file")
  }
  # TRISK (#112) joins on company_id; target_market_share() refuses extra loan book columns.
  with_ids <- matched |>
    mutate(key = tolower(trimws(name_abcd))) |>
    left_join(companies, by = c("key", sector_abcd = "sector")) |>
    select(-key)
  if (anyNA(with_ids$company_id)) stop("a matched loan has no company_id in the production file")

  shares <- r2dii.analysis::target_market_share(matched, abcd, scenario, region_isos)
  wanted <- c("projected", paste0("target_", target))
  at_target <- shares |>
    filter(year == inputs$target_year, region == inputs$region, metric %in% wanted) |>
    select(sector, technology, metric, technology_share) |>
    tidyr::pivot_wider(names_from = metric, values_from = technology_share)
  if (nrow(at_target) == 0 || !all(wanted %in% names(at_target))) {
    stop(sprintf("no %s shares for region %s in %d", target, inputs$region, inputs$target_year))
  }
  technologies <- at_target |>
    rename(projected_share = projected, target_share = all_of(wanted[[2]])) |>
    # No projected row means the matched companies produce none of that technology.
    mutate(projected_share = coalesce(projected_share, 0)) |>
    left_join(r2dii.data::increasing_or_decreasing, by = c("sector", "technology")) |>
    mutate(aligned = ifelse(
      increasing_or_decreasing == "increasing",
      projected_share >= target_share,
      projected_share <= target_share
    )) |>
    arrange(sector, technology)
  target_sources <- unique(scenario$scenario_source[
    scenario$scenario == target & scenario$region == inputs$region
  ])
  region_iso_codes <- region_isos |>
    filter(region == inputs$region, source %in% target_sources) |>
    pull(isos) |>
    tolower() |>
    unique()
  matched_techs <- abcd |>
    mutate(
      key = tolower(trimws(name_company)),
      sector = tolower(sector),
      technology = tolower(technology),
      plant_location = tolower(plant_location)
    ) |>
    semi_join(
      with_ids |>
        filter(loan_size_outstanding > 0) |>
        mutate(key = tolower(trimws(name_abcd)), sector = tolower(sector_abcd)) |>
        distinct(key, sector),
      by = c("key", "sector")
    ) |>
    filter(
      year == inputs$target_year,
      plant_location %in% region_iso_codes,
      !is.na(production),
      production > 0
    ) |>
    distinct(sector, technology)
  # r2dii.analysis::join_abcd_scenario_() drops technologies absent from the scenario
  # before target_market_share() returns, so compare against matched companies' abcd too.
  dropped_by_engine <- anti_join(matched_techs, technologies, by = c("sector", "technology"))
  skipped <- bind_rows(
    technologies |> filter(is.na(aligned)) |> select(sector, technology),
    dropped_by_engine
  ) |>
    distinct(sector, technology) |>
    arrange(sector, technology)
  warnings <- sprintf(
    "%s %s left out: no %s target share or no increasing/decreasing direction in r2dii.data",
    skipped$sector, skipped$technology, target
  )
  technologies <- technologies |> filter(!is.na(aligned))
  if (nrow(technologies) == 0) stop("no technology has both a projected and a target share")
  by_sector <- technologies |> group_by(sector) |> summarise(aligned = all(aligned))

  raw <- list(
    format = "pacta_loanbook_alignment/v1",
    target_scenario = target,
    region = inputs$region,
    target_year = inputs$target_year,
    matched_loanbook = with_ids,
    target_market_share = shares
  )
  write_json(raw, RAW_RESULT, auto_unbox = TRUE, digits = NA, na = "null", dataframe = "rows")

  outstanding <- sum(loanbook$loan_size_outstanding)
  matched_outstanding <- sum(matched$loan_size_outstanding)
  result <- list(
    target_scenario = target,
    region = inputs$region,
    start_year = min(shares$year[shares$metric == wanted[[2]]]),  # where the shares start
    target_year = inputs$target_year,
    total_loans = nrow(loanbook),
    matched_loans = nrow(matched),
    matched_loan_share = matched_outstanding / outstanding,
    technologies = technologies |>
      select(sector, technology, projected_share, target_share, aligned),
    aligned_sectors = I(by_sector$sector[by_sector$aligned]),
    misaligned_sectors = I(by_sector$sector[!by_sector$aligned])
  )
  if (nrow(matched) < nrow(loanbook)) {
    warnings <- c(warnings, sprintf(
      "%d of %d loans (%.1f %% of outstanding value) matched no company and are left out",
      nrow(loanbook) - nrow(matched), nrow(loanbook), 100 * (1 - result$matched_loan_share)
    ))
  }
  list(result = result, warnings = warnings)
}

run <- function(args) {
  input_path <- args[[which(args == "--input") + 1]]
  out <- args[[which(args == "--out") + 1]]
  inputs <- read_json(input_path, simplifyVector = TRUE)
  setwd(out)
  done <- alignment(inputs)
  digest <- strsplit(system2("sha256sum", c("--", RAW_RESULT), stdout = TRUE), " ")[[1]][[1]]
  list(
    schema_version = "0.1",
    status = "succeeded",
    engine_version = engine_version(),
    normalized_result = done$result,
    raw_result = list(path = RAW_RESULT, sha256 = digest, media_type = "application/json"),
    assumptions = I(c(
      "Loans matched to companies by name with a match score of 1 only (r2dii.match)",
      "Production weighted by each matched loan's outstanding amount (r2dii.analysis default)"
    )),
    warnings = I(done$warnings)
  )
}

failed <- function(message) {
  list(
    schema_version = "0.1",
    status = "failed",
    engine_version = engine_version(),
    assumptions = I(character(0)),
    warnings = I(character(0)),
    error = list(message = substr(paste("pacta:", message), 1, ERROR_LIMIT))
  )
}

args <- commandArgs(trailingOnly = TRUE)
if (length(args) >= 1 && args[[1]] == "version") {
  emit(list(engine_version = engine_version()))
} else if (length(args) >= 1 && args[[1]] == "run") {
  emit(tryCatch(run(args), error = function(e) failed(conditionMessage(e))))
} else {
  message("usage: run.R run --run-type <name> --input <input.json> --out <folder> | version")
  quit(status = 2)
}
