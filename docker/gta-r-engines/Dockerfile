FROM rocker/r-ver:4.5.3@sha256:f5a72ffeea7ed592b2a5990f87101beef8ef3cae0e4ff7327088e80368f0aef9

ARG CRAN_SNAPSHOT=https://p3m.dev/cran/__linux__/noble/2026-04-23

LABEL org.opencontainers.image.title="gta-r-engines" \
      org.opencontainers.image.description="Pinned R runtime with PACTA (r2dii.*) and TRISK (trisk.model) for gta." \
      org.opencontainers.image.source="https://github.com/TukuCorp/gta-2050"

# libuv1t64 is required at runtime by the prebuilt fs package binary on Ubuntu noble.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libuv1t64 \
    && rm -rf /var/lib/apt/lists/*

COPY packages.txt /usr/local/share/gta-r-engines/packages.txt

RUN CRAN_SNAPSHOT="${CRAN_SNAPSHOT}" Rscript -e ' \
      snapshot <- Sys.getenv("CRAN_SNAPSHOT"); \
      lines <- trimws(readLines("/usr/local/share/gta-r-engines/packages.txt")); \
      lines <- lines[nzchar(lines) & !startsWith(lines, "#")]; \
      parts <- strsplit(lines, "[[:space:]]+"); \
      cran <- Filter(function(p) identical(p[1], "cran"), parts); \
      gh <- Filter(function(p) identical(p[1], "github"), parts); \
      cran_pkgs <- vapply(cran, `[[`, character(1), 2); \
      install.packages(cran_pkgs, repos = snapshot, dependencies = c("Depends", "Imports", "LinkingTo")); \
      for (entry in cran) { \
        got <- packageVersion(entry[2]); \
        if (got != package_version(entry[3])) { \
          stop(sprintf("version mismatch for %s: expected %s, got %s", entry[2], entry[3], as.character(got))); \
        } \
      }; \
      for (entry in gh) { \
        url <- sprintf("https://github.com/%s/archive/%s.tar.gz", entry[2], entry[3]); \
        remotes::install_url(url, dependencies = FALSE, upgrade = "never", build_vignettes = FALSE); \
        pkg <- sub("^.*/", "", entry[2]); \
        got <- packageVersion(pkg); \
        if (got != package_version(entry[4])) { \
          stop(sprintf("version mismatch for %s: expected %s, got %s", pkg, entry[4], as.character(got))); \
        } \
      } \
    ' \
    && rm -rf /usr/local/lib/R/site-library/trisk.model/testdata /tmp/Rtmp*

RUN { \
      printf '%s\n' \
        "Third-party notices and GPL source offer for ghcr.io/tukucorp/gta-r-engines" \
        "" \
        "This image is mixed-licence and redistributes GPL-licensed software (R 4.5.3, trisk.model 2.7.0, and GPL CRAN packages)." \
        "Full GNU GPL v2 and v3 licence texts are shipped at /usr/local/lib/R/share/licenses/GPL-2 and GPL-3." \
        "" \
        "Corresponding source code:" \
        "- R 4.5.3: https://github.com/wch/r-source (tag R-4-5-3) and CRAN R-4.5.3.tar.gz" \
        "- CRAN packages (snapshot 2026-04-23): https://p3m.dev/cran/2026-04-23" \
        "- trisk.model 2.7.0 (GPL-3.0-only): https://github.com/Theia-Finance-Labs/trisk.model/archive/748ef51fd2d25a8e184a128bb7de71a39657ea85.tar.gz" \
        "  (inst/testdata removed during image build per DEC-021)" \
        "" \
        "Written source offer: for at least three years from distribution, corresponding source" \
        "for all GPL-licensed components in this image is available at the exact pinned URLs above" \
        "and via https://github.com/TukuCorp/gta-2050." \
        "" \
        "Installed R packages (Package Version License):"; \
      Rscript -e ' \
        ip <- installed.packages()[, c("Package", "Version", "License"), drop = FALSE]; \
        ip <- ip[order(ip[, "Package"]), , drop = FALSE]; \
        cat(sprintf("%s\t%s\t%s\n", ip[, 1], ip[, 2], ip[, 3]), sep = "") \
      '; \
    } > /usr/local/share/gta-r-engines/NOTICES.txt
