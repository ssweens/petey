# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Initial release of Petey
- OpenAI-compatible mock LLM server
- Dual operating modes: Queue and Parrot
- Full OpenAI API compatibility (`/v1/chat/completions`, `/v1/models`)
- Server-Sent Events streaming support
- Tool calling (single and parallel)
- Reasoning content support
- CLI interface
- Python library interface

### Features
- Queue mode for deterministic testing
- Parrot mode for dynamic response parsing
- JSON tool request parsing
- Mock model discovery
- Configurable host/port
- Debug logging support

### Documentation
- Complete README with installation and usage examples
- API documentation
- Development setup instructions
- Contribution guidelines
- Security policy

### Development
- GitHub Actions CI/CD pipeline
- Test suite with pytest
- Code formatting with Black
- Type checking with MyPy
- Linting with Ruff
- Comprehensive .gitignore
- Python package metadata and classifiers

## [0.1.0] - 2025-01-11

### Added
- Initial public release
- Apache 2.0 licensing