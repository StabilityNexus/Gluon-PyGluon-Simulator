# CHANGELOG

<!-- version list -->

## v5.0.0 (2026-12-09)

### Chores

- Refresh pixi.lock after the 4.0.0 release
  ([`96efcc2`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/96efcc2e29e538dc8dca2f217f4e94e467db8bc0))

### Documentation

- Remove unecessary description in readme
  ([`fe97a1f`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/fe97a1f05311bf86472b55df5b0ccac5a7986697))

- Rewrite the README and AGENTS.md for the v5 API
  ([`908ef1b`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/908ef1b549c975adf7c4d0d4cb0928c0692d457b))

### Features

- Add typed reaction steps and per-step sequence results
  ([`07ab92f`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/07ab92fb00f004678a5bb050d9cfcb81a678c45a))

- Replace execute with mutate-based reactions returning before/after states
  ([`098f5db`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/098f5dbd818cf21518927d83e0de8fe46a8d82c2))

- Typed money classes, frozen reactor states, and GluonResult
  ([`245d63b`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/245d63b0802f23b634f65b7b2d499f3d2874c5bf))

### Testing

- Port the suite to the v5 API and pin the mutate identity contract
  ([`c3ae708`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/c3ae7083bf6e09b6150f924a2d178810e76d9b04))


## v4.0.0 (2026-11-29)

### Chores

- Add MIT license
  ([`0e33bab`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/0e33bab17ecc016da28a4546afa9e76cc4f958c5))

### Continuous Integration

- Bump actions to node 24 runtimes
  ([`3340834`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/3340834462c9f510a559de62fa912f93b84fe0c5))

### Documentation

- Fix the sequence alias comment after the type variable rename
  ([`37d92e7`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/37d92e742d8bf9e14b3c2e7e5931987b4cb77e68))

- Record the planned user state and reaction sequence API
  ([`254d48d`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/254d48da00ef5307a29f2cc859bd3b86f2d997ec))

- Require agents to verify the current branch before committing
  ([`638880f`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/638880f2e293cbe6283651468e81ec03a7d49b9b))

### Features

- Add reaction sequence execution
  ([`374dee4`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/374dee4e8c3e2539c3f37705675f2f07496d8318))

### Refactoring

- Drop the unreachable execute dispatch guard
  ([`57fa6fb`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/57fa6fb36edc3d726245f05fb85d47fe306f2aaa))

- Make execute_sequence extensible via a per-reaction hook
  ([`4b3f373`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/4b3f373a111f1b2753737db7d648608a846ac740))

- Parameterize reactors by their reaction type
  ([`03b4a07`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/03b4a07a6422ef645d689a5c4f9976ee16a00b36))

- Rename GluonReaction to GluonWReaction and drop the sequence alias
  ([`c5110e7`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/c5110e753867a8e626f7e7ba8f0062516f1034b5))

- Rename the reactor type variables to StateS and ReactionR
  ([`25aefb3`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/25aefb3138fb44058ad99403490b756846b2afe8))

- Rename the reactor type variables to StateS and ReactionR
  ([`9640bf6`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/9640bf6bb216dbb6fd4df936b35b59df70113069))

### Testing

- Add reaction sequence tests
  ([`037ea31`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/037ea311342912ad75ff57da179197538473d327))

- Import BasecoinPerNeutron for the extension hook signature
  ([`acc21bd`](https://github.com/StabilityNexus/Gluon-PyGluon-Simulator/commit/acc21bd0c5b60872bfc2738f6f5b45dfd852e800))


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
