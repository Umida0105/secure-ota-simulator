# Contributing to secure-ota-simulator

Thank you for your interest in contributing. By participating, you agree to
follow the [Code of Conduct](CODE_OF_CONDUCT.md).

## Ways to Contribute

- Report bugs using the bug report issue template.
- Propose enhancements using the feature request issue template.
- Improve code, tests, or documentation through a pull request.

**Do not report security vulnerabilities in public issues.** Follow the
[Security Policy](SECURITY.md) instead.

## Workflow

1. For significant changes, open an issue first to discuss the approach.
2. Fork the repository and make your changes in your fork.
3. Keep each change focused, and update tests and documentation with it.
4. Add user-visible changes to the `Unreleased` section of
   [CHANGELOG.md](CHANGELOG.md).
5. Open a pull request against `main` and complete the template.

## Commit Messages

This project uses [Conventional Commits](https://www.conventionalcommits.org/en/v1.0.0/):

```text
<type>[optional scope]: <description>
```

| Type       | Use for                                       |
| ---------- | --------------------------------------------- |
| `feat`     | A new feature                                 |
| `fix`      | A bug fix                                     |
| `docs`     | Documentation-only changes                    |
| `test`     | Adding or correcting tests                    |
| `refactor` | Code changes that do not alter behavior       |
| `ci`       | CI configuration changes                      |
| `chore`    | Maintenance, tooling, and dependency updates  |

Mark breaking changes with `!` after the type or scope, or with a
`BREAKING CHANGE:` footer.

## Style

- Write code, comments, and documentation in English.
- Follow the formatting rules in [.editorconfig](.editorconfig).

## Security Requirements

- Never commit private keys, certificates, credentials, or `.env` files, even
  if they are only used for testing. Generate them locally.
- Use well-established cryptographic libraries. Do not implement cryptographic
  primitives.
- Do not add options that silently disable certificate or signature
  verification.
- Update the [threat model](docs/threat-model.md) when a change affects a trust
  boundary or security control.

## License

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE).
