# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-12-19

### Added

- Repository structure and open-source governance files.
- Issue templates, pull request template, and Dependabot configuration.
- Initial drafts of the architecture and threat model documents.
- Certificate generation script for the simulator PKI and Ed25519 signing keys.
- Firmware manifest signing script covering version, hardware ID, size, and digest.
- Nginx gateway with TLS 1.3, mutual TLS, and rate limiting.
- OTA server that publishes the signed manifest and firmware packages.
- ECU client with update verification, A/B slots, and automatic rollback.
- Docker Compose topology with separate internal and fleet networks.
- Dummy firmware preparation script and end-to-end integration test.
- CI workflow with an end-to-end test, secret scanning, image scanning, and
  configuration checks.
- README with an overview, quick start, and test scenarios.

### Security

- Alpine packages are upgraded during image builds to include the latest fixes.
- pip is removed from the runtime images.

[Unreleased]: https://github.com/Umida0105/secure-ota-simulator/commits/main
[0.1.0]: https://github.com/Umida0105/secure-ota-simulator/releases/tag/v0.1.0
