# Contributing to tourniquet

Thanks for helping improve tourniquet. Bug reports, documentation fixes and code contributions are welcome.

## Set up, build and test

Install [Blood](https://github.com/anomalyco/blood) `0.0.25`, the version pinned in `package.blood`. On Windows, you also need Clang 16+, `lld-link`, MSVC C++ Build Tools and the Windows SDK.

```sh
blood build
blood test
blood check
blood lint
```

Run a subset of tests with `blood test -k <text>`. Tests live alongside the source in `src/*_tests.blood`.

## Pull requests

1. For a larger change or a new feature, open an [issue](https://github.com/Andrea-Cavallo/tourniquet/issues) first to discuss it.
2. Fork the repository and create a branch from `main`.
3. Make a focused change, add tests for behavior changes, and update the documentation when needed.
4. Run `blood test`, `blood check`, `blood lint` and `blood build`, one at a time.
5. Open a pull request against `main` describing the change and how you tested it.

Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Report security vulnerabilities privately, as described in [SECURITY.md](SECURITY.md). Contributions are licensed under the [MIT License](LICENSE).
