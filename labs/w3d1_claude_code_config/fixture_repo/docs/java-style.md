# Java style for the legacy routing engine

- Target Java 8. Don't use `var`, records, or text blocks.
- Use the existing `RouteResult` value type instead of returning `null`.
- Every public method in `com.atlasfreight.routing` has a JUnit 4 test.
