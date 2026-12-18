# Security Policy

## Supported Versions

Until the first stable release, only the latest minor version receives security
fixes.

| Version | Supported                |
| ------- | ------------------------ |
| 0.1.x   | Yes (in development)     |
| < 0.1   | No                       |

## Reporting a Vulnerability

**Do not disclose vulnerabilities in public issues, discussions, or pull
requests.**

Report them through GitHub private vulnerability reporting: open the
repository's **Security** tab and select **Report a vulnerability**, or use
[this link](https://github.com/Umida0105/secure-ota-simulator/security/advisories/new).

Please include:

- The affected component and version or commit
- A description of the issue and its potential impact
- Steps to reproduce, or a proof of concept
- Any suggested mitigation

Do not include real private keys, credentials, or personal data.

## Response Targets

These are best-effort targets, not guarantees.

| Stage                      | Target                       |
| -------------------------- | ---------------------------- |
| Acknowledgement            | Within 3 business days       |
| Initial assessment         | Within 10 business days      |
| Fix or mitigation plan     | Within 90 days of the report |

We follow coordinated disclosure. Please keep the details private until a fix is
available or a disclosure date has been agreed. Reporters are credited in the
advisory unless they prefer to remain anonymous.

## Scope

In scope: flaws in this repository's code, configuration, or documentation that
weaken a control described in the [threat model](docs/threat-model.md).

Out of scope:

- Vulnerabilities in third-party dependencies that should be reported upstream,
  unless this project uses the dependency insecurely
- Testing against systems you do not own or have permission to test

## Intended Use

This project is an educational simulator. It is not intended for use in
production vehicles or safety-critical systems.
