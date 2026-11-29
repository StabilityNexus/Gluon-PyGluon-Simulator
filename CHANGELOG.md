# CHANGELOG

<!-- version list -->

## v3.0.0 (2026-11-29)

### Refactoring

- Move gluon under the stablecoins category package
  ([`7a87529`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/7a87529f0ab6820dce8b355836425730b78e3d04))

- Move protocol types to the gluon package and simplify execution typing
  ([`5e7eaf8`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/5e7eaf878d6e54827466ca1a952782bc70f722ad))

- Parameterize reactors by their state type
  ([`08306d4`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/08306d4d84756e975322435ac2754fa3814a1801))


## v2.0.0 (2026-11-28)

### Bug Fixes

- Align Gluon Z beta decay fees with the paper
  ([`6777a4b`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/6777a4b1d931e1a30f1a16c6d13bd28b2c64c35a))

- Narrow execute balance types per reaction
  ([`bdb3d29`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/bdb3d299b4c371800fcd5339c60cb4ab3835f4ec))

- Use protocol balance types in execute asserts
  ([`11a4c25`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/11a4c253c5b4614a5906ad74ce156bd7541dd1f0))

### Continuous Integration

- Add pyright type checking
  ([`fa00209`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/fa00209fafd0e18d893df1e021529f6cd1c0596a))

### Documentation

- Rewrite AGENTS.md without tool-specific references
  ([`275b9af`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/275b9afcf838227738cbc2d2030561991a4a3811))

- Tighten AGENTS.md for agent onboarding
  ([`01a1ab6`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/01a1ab6aeb8d29f1e82d3ed3f0c0450deeb8d76f))

### Features

- Add Gluon W reactor
  ([`fba2abb`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/fba2abbddf2323d0b16da00f3047e40539be90ac))

- Remove Gluon Z reactor pending paper clarification
  ([`ff80238`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/ff802387e305b2c999e91ac6455843fe13588199))

### Testing

- Add Gluon Z and W reactor test suites
  ([`ec8558e`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/ec8558e1944322d6c882cb9683653c86e3fff33e))

### Breaking Changes

- GluonZReactor, GluonZReactorParameters and GluonZReactorState are removed from the public API. Use
  GluonWReactor instead.


## v1.0.0 (2026-11-28)

- Initial Release
