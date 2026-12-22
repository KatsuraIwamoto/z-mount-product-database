# Coding guidelines

Apply these rules to new or changed code, including tests. Write all comments and
docstrings in English. Keep changes small enough to review. Leave unrelated code,
names, and formatting alone.

## Structure and names

- Give each function one responsibility. Separate data transformations from file I/O
  and UI updates. Avoid mutating inputs. Document intentional mutations.
- Group code by responsibility and keep state with the code that owns it. Split files
  only when there is a reason beyond line count. Share an implementation only when
  its callers rely on the same rule and would change together.
- Write identifiers in English. Use `PascalCase` for classes and types. Name functions
  for their actions and booleans for positive conditions. Include units in names for
  time and length, as in `timeout_ms` or `lengthMm`. Preserve JSON keys, URL parameters,
  extension message names, and other identifiers defined by external contracts.
- Use `UPPER_SNAKE_CASE` for fixed limits, lookup tables, and other constants.
  In JavaScript, ordinary values and functions keep `camelCase` even with `const`.
- Use `snake_case` for Python files, functions, and variables. Annotate parameters
  and return types on `def` and `async def`, including test helpers.
  Follow the Ruff and strict mypy settings in [pyproject.toml](../../../../pyproject.toml).
- Use `kebab-case` for JavaScript filenames, `camelCase` for functions and variables,
  two spaces for indentation, double quotes, and semicolons. Apply the same style
  to inline scripts. In CSS, indent by two spaces, scope selectors to the relevant
  component, and reuse existing custom properties where applicable.

## Data and errors

- Validate external inputs where they enter the program. A Python `cast` performs no
  runtime validation. Preserve the [value states](../../../../docs/en/value-rules.md#value-states)
  for each field. For example, `if record.get(key)` treats a missing key, `null`, `[]`,
  `false`, and zero alike.
- Keep repository validation read-only. Report the repository-relative path, the
  reason for failure, and the field when applicable. Order diagnostics consistently.
- In Z Product Compare, keep the displayed data and errors consistent with the
  latest selection even when requests finish out of order. Apply the same rule
  to tab navigation in the extension. Distinguish a failed request from an empty
  result in both UI languages.

## File descriptions

Start each source file with one English sentence explaining its purpose. Name the
data it handles, the screen it controls, or the result it produces. Add design
reasons or constraints where needed. In test files, identify the behavior under
test. Include test helpers and Python `__init__.py` files. Exclude generated files,
third-party files, and configuration.

| File | Format and placement |
| --- | --- |
| Python | Put a module docstring before all imports, including `from __future__`. |
| JavaScript | Use `/** @file ... */` before the code, separate from the first function's JSDoc. |
| CSS | Use `/* ... */` to identify the component and the purpose of its styles. |
| HTML | Place `<!-- ... -->` after the doctype. Describe the page once, including the role of embedded scripts and styles. |

## Functions, methods, and callbacks

Document every new or changed function and method in English, regardless of length
or visibility. Include nested functions, callbacks, anonymous functions, tests, and
test helpers. Document classes as well. Start with one sentence stating the purpose.
For a test, say what happens under the condition it exercises.

Include each applicable item, even for short functions.

| Describe | Python docstring | JavaScript JSDoc |
| --- | --- | --- |
| Each parameter's meaning, units, constraints, and behavior when omitted | `Args:` | `@param` |
| What each return value means and when it occurs, including results that indicate missing data or failure | `Returns:` | `@returns` |
| Exceptions that reach the caller, including those propagated from other calls, their types, triggers, and the state after failure | `Raises:` | `@throws` |

- Use docstrings for Python classes, `def`, and `async def`. Explain a lambda in
  a preceding comment and make its types inferable from the call or assignment.
- Use JSDoc for JavaScript classes and functions, including assigned arrow functions
  and functions in HTML. Specify parameter and return types.
- For an anonymous callback passed directly to a call such as `map` or
  `addEventListener`, a preceding comment may replace JSDoc. Omit types only
  when the call and body make them clear. Explain the callback's purpose and
  include every other applicable item in the table.
- Explain when side effects occur and what state remains afterward. Define what
  counts as completion for asynchronous work. For a Promise, describe the resolved
  value and when and why it rejects in `@returns`. Use `@throws` for synchronous
  exceptions that escape the call.
- Use inline comments to explain design decisions and constraints that the code
  alone cannot convey.

## Tests

- Cover behavior changes and bug fixes with automated tests that can run independently.
  Use pytest for Python. Name each test for the condition and expected outcome.
  For asynchronous behavior, wait for the relevant response or state change.
- Use small fixtures for boundary cases and invalid inputs. Derive expected values
  independently of the implementation under test.
- Explain unusual assumptions and limits.
- For UI changes, test the interaction itself. If the existing tools cannot automate
  it, a manual browser check may replace the automated test for that interaction only.
  Report the steps, expected result, and actual result. Keep automated coverage
  for the underlying logic.
  A markup assertion alone cannot verify the response to a click.
- For generation changes, compare the output with the committed files byte for byte.
  When changing how files are replaced, test rollback after an interruption.
