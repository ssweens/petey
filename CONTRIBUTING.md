# Contributing to Petey

We love your input! We want to make contributing to Petey as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features
- Becoming a maintainer

## Development Process

We use GitHub to host code, to track issues and feature requests, as well as accept pull requests.

## Pull Requests

Pull requests are the best way to propose changes to the codebase. We actively welcome your pull requests:

1. Fork the repo and create your branch from `main`.
2. If you've added code that should be tested, add tests.
3. If you've changed APIs, update the documentation.
4. Ensure the test suite passes.
5. Make sure your code lints.
6. Issue that pull request!

## Any contributions you make will be under the Apache Software License 2.0

In short, when you submit code changes, your submissions are understood to be under the same [Apache 2.0 License](http://www.apache.org/licenses/LICENSE-2.0) that covers the project. Feel free to contact the maintainers if that's a concern.

## Report bugs using GitHub's issue tracker

We use GitHub issues to track public bugs. Report a bug by [opening a new issue](https://github.com/ssweens/petey/issues).

## Write bug reports with detail, background, and sample code

**Great Bug Reports** tend to have:

- A quick summary and/or background
- Steps to reproduce
  - Be specific!
  - Give sample code if you can
- What you expected would happen
- What actually happens
- Notes (possibly including why you think this might be happening, or stuff you tried that didn't work)

## Development Setup

1. Clone the repository:
   ```bash
   git clone https://github.com/ssweens/petey.git
   cd petey
   ```

2. Set up the development environment:
   ```bash
   pip install -e ".[dev]"
   ```

3. Run the tests to make sure everything works:
   ```bash
   pytest
   ```

## Coding Style

We use the following tools to maintain code quality:

- **Black**: For code formatting
- **Ruff**: For linting and code analysis
- **MyPy**: For type checking

Before submitting a pull request, please run:

```bash
# Format code
black petey/ tests/

# Lint code
ruff check petey/ tests/

# Type check
mypy petey/
```

## License

By contributing, you agree that your contributions will be licensed under its Apache 2.0 License.

## Questions?

Feel free to open an issue or reach out to the maintainers. We're here to help!