# Changelog

Scored changes (weights, half-lives, k, thresholds, lambda, dissent caps, attribution weights, confidence formulas, tag vocabulary, template contents, new templates or classes) bump the MINOR version and need an entry with old value, new value, reason and approver, plus a full replay of the stored baseline before and after. Wording-only changes bump PATCH. Pipeline or band-meaning changes bump MAJOR.

## 0.1.0-draft (2026-12-14)

Status: draft, not released, unvalidated.

- Initial scaffold: six-phase model (P1 to P6) with decaying multipliers and saturation, parameters in config/params.json.
- Worker layout: six phase workers, four actor-class workers, a skeptic with logged and weighted dissent, two isolated template tracks, a deterministic coordinator.
- Double-count guards G1 to G6 and claimed-versus-verified weighting.
- Templates: AI-misuse warning template and pandemic tabletop template, each with independent input confidence.
- Counts-only sample baseline and baseline format.
- Dependency-free reference implementation and synthetic example data.
- New values introduced in this version, all judgment calls: skeptic lambda 0.5, dissent caps 1.0 / 0.75 / 0.5, verdict threshold 0.5, attribution weights 1.0 / 0.6 / 0.3 / 0, evidence-confidence weights 0.4 / 0.3 / 0.3, template-confidence weights 0.5 / 0.3 / 0.2.
