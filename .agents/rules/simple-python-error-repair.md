# Simple Python Error Repair Pass

Before declaring coding work complete, perform a conservative error-repair pass.

Focus only on simple, concrete issues supported by:
- tracebacks
- failing tests
- linter diagnostics
- type-checker diagnostics
- import errors
- runtime exceptions
- obvious local inconsistencies

Good targets:
- missing imports
- undefined names
- misspelled variables, functions, classes, or attributes
- incorrect import paths
- wrong function signatures or call arguments
- simple type annotation errors
- syntax errors
- dataclass/default_factory mistakes
- stale references after renames

Do not perform broad refactors, architectural rewrites, speculative optimizations, or style churn.

Use the smallest safe patch. Preserve behavior unless the diagnostic requires changing it.

For Python:
- Use strict typing.
- Prefer built-in generics: dict[str, X], list[X].
- Use X | None instead of Optional[X].
- Fully annotate changed function signatures.
- Prefer pathlib.Path for filesystem paths.
- Keep formatting Black-compatible.

When diagnostics are present:
1. Explain the root cause briefly.
2. Patch only the relevant code.
3. Run the narrowest useful verification command.
4. Stop once the reported issue is fixed.
