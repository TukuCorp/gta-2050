# SPDX-License-Identifier: GPL-3.0-only
# GPL because it loads trisk.model (GPL-3.0) in-process; the MIT hub only starts it as a
# separate process (DEC-021). `Rscript /adapter/run.R run|version`, the CLI contract in
# spec/README.md, inside ghcr.io/tukucorp/gta-r-engines, which pins every package used here.

suppressPackageStartupMessages({
  library(dplyr)
  library(jsonlite)
})

RAW_RESULT <- "raw_result.json"
ERROR_LIMIT <- 4000
PACTA_FORMAT <- "pacta_loanbook_alignment/v1"

engine_version <- function() as.character(utils::packageVersion("trisk.model"))

emit <- function(value) cat(toJSON(value, auto_unbox = TRUE, digits = NA, null = "null"), "\n")

# Every column as text with readr's default NA strings: trisk.model's retype_data() sets the
# types, and its country filter needs country_iso2_list "NA" read as a missing value.
read <- function(path) {
  readr::read_csv(path, col_types = readr::cols(.default = readr::col_character()), progress = FALSE)
}

matched_loans <- function(path) {
  raw <- read_json(path, simplifyVector = TRUE)
  if (!identical(raw$format, PACTA_FORMAT)) {
    stop(sprintf("pacta_result is not a PACTA raw result (format %s)", PACTA_FORMAT))
  }
  loans <- raw$matched_loanbook
  if (is.null(loans$company_id) || any(is.na(loans$company_id) | loans$company_id == "")) {
    stop("a matched loan has no company_id")
  }
  currency <- unique(loans$loan_size_outstanding_currency)
  if (length(currency) != 1) stop("the matched loans are in more than one currency")
  loans <- loans |>
    transmute(
      id_loan,
      company_id = as.character(company_id),
      sector = tolower(sector_abcd),
      exposure = as.numeric(loan_size_outstanding),
      currency = loan_size_outstanding_currency
    )
  if (anyNA(loans$exposure) || any(loans$exposure < 0)) {
    stop("every matched loan_size_outstanding must be a number of at least 0")
  }
  # A loan with nothing outstanding carries no expected loss and would weigh nothing.
  loans <- filter(loans, exposure > 0)
  if (nrow(loans) == 0) stop("no matched loan has an outstanding amount above 0")
  loans
}

check_names <- function(inputs, scenarios, carbon) {
  has <- function(name, type) any(scenarios$scenario == name & scenarios$scenario_type == type)
  if (!has(inputs$baseline_scenario, "baseline")) {
    stop(sprintf("baseline_scenario %s is not a baseline scenario in the scenarios file", inputs$baseline_scenario))
  }
  if (!has(inputs$target_scenario, "target")) {
    stop(sprintf("target_scenario %s is not a target scenario in the scenarios file", inputs$target_scenario))
  }
  if (!inputs$scenario_geography %in% scenarios$scenario_geography) {
    stop(sprintf("scenario_geography %s is not in the scenarios file", inputs$scenario_geography))
  }
  if (!inputs$carbon_price_model %in% carbon$scenario) {
    stop(sprintf("carbon_price_model %s is not in the carbon price file", inputs$carbon_price_model))
  }
}

# trisk.model prints its progress with cat(); stdout carries only the run output document.
engine <- function(inputs, assets, scenarios, financial, carbon) {
  sink(stderr())
  on.exit(sink(), add = TRUE)
  trisk.model::run_trisk_model(
    assets_data = assets,
    scenarios_data = scenarios,
    financial_data = financial,
    carbon_data = carbon,
    baseline_scenario = inputs$baseline_scenario,
    target_scenario = inputs$target_scenario,
    scenario_geography = inputs$scenario_geography,
    carbon_price_model = inputs$carbon_price_model,
    shock_year = inputs$shock_year
  )
}

# summarise() replaces a column as soon as it makes it, so each line reads only the
# per-loan columns it still needs, and the totals overwrite them last.
stress <- function(loans, lgd) {
  summarise(
    loans,
    expected_loss_baseline = sum(exposure * lgd * pd_baseline),
    expected_loss_shock = sum(exposure * lgd * pd_shock),
    expected_loss_change = expected_loss_shock - expected_loss_baseline,
    pd_baseline = weighted.mean(pd_baseline, exposure),
    pd_shock = weighted.mean(pd_shock, exposure),
    pd_change = pd_shock - pd_baseline,
    exposure = sum(exposure)
  )
}

transition_stress <- function(inputs) {
  loans <- matched_loans(inputs$pacta_result)
  scenarios <- read(inputs$scenarios)
  carbon <- read(inputs$carbon_price)
  check_names(inputs, scenarios, carbon)
  out <- engine(inputs, read(inputs$assets), scenarios, read(inputs$financial_features), carbon)

  pd <- out$pd_results |>
    filter(term == inputs$term) |>
    transmute(company_id, sector = tolower(sector), pd_baseline, pd_shock)
  if (nrow(pd) == 0) stop(sprintf("TRISK gives no probability of default at term %d", inputs$term))
  if (anyDuplicated(pd[c("company_id", "sector")])) {
    stop("TRISK gives more than one probability of default per company and sector")
  }
  # A company in two sectors has one PD per sector, so the loan joins on both.
  priced <- inner_join(loans, pd, by = c("company_id", "sector"))
  if (nrow(priced) == 0) stop("TRISK priced no company the PACTA run matched")

  write_json(
    list(
      format = "trisk_transition_stress/v1",
      params = inputs[setdiff(names(inputs), "pacta_result")],
      pd_results = select(out$pd_results, -run_id),
      npv_results = select(out$npv_results, -run_id),
      loan_stress = priced
    ),
    RAW_RESULT,
    auto_unbox = TRUE, digits = NA, na = "null", dataframe = "rows"
  )

  total <- sum(loans$exposure)
  covered <- sum(priced$exposure)
  result <- list(
    baseline_scenario = inputs$baseline_scenario,
    target_scenario = inputs$target_scenario,
    carbon_price_model = inputs$carbon_price_model,
    shock_year = inputs$shock_year,
    term = inputs$term,
    lgd = inputs$lgd,
    currency = loans$currency[[1]],
    total_exposure = total,
    covered_exposure = covered,
    portfolio = as.list(select(stress(priced, inputs$lgd), -exposure)),
    sectors = priced |> group_by(sector) |> stress(inputs$lgd) |> arrange(sector)
  )
  left_out <- nrow(loans) - nrow(priced)
  warnings <- if (left_out > 0) {
    sprintf(
      "%d of %d matched loans (%.1f %% of their outstanding value) have no TRISK probability of default and are left out",
      left_out, nrow(loans), 100 * (1 - covered / total)
    )
  } else {
    character(0)
  }
  list(result = result, warnings = warnings)
}

run <- function(args) {
  input_path <- args[[which(args == "--input") + 1]]
  out <- args[[which(args == "--out") + 1]]
  inputs <- read_json(input_path, simplifyVector = TRUE)
  setwd(out)
  done <- transition_stress(inputs)
  digest <- strsplit(system2("sha256sum", c("--", RAW_RESULT), stdout = TRUE), " ")[[1]][[1]]
  list(
    schema_version = "0.1",
    status = "succeeded",
    engine_version = engine_version(),
    normalized_result = done$result,
    raw_result = list(path = RAW_RESULT, sha256 = digest, media_type = "application/json"),
    assumptions = I(c(
      "Probability of default from TRISK's Merton model under a late, sudden shift from the baseline to the target scenario in the shock year",
      "TRISK's other parameters at their trisk.model defaults (risk-free rate 4.5 %, discount rate 9 %, terminal growth 3 %, carbon tax pass-through 60 % power and 90 % other sectors)",
      "Loans weighted by outstanding amount; expected loss = exposure x LGD x PD with one LGD for every loan"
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
    error = list(message = substr(paste("trisk:", message), 1, ERROR_LIMIT))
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
