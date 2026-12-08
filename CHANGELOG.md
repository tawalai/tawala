# Changelog

## v1.0.0

* Require Python 3.11 or later.
* Align SDK models, risk instance descriptions, and partial updates with the
  corresponding backend API.
* Add model and system detail operations and limit HTTP status retries to GET.
* Expand governance examples and illustrations, including a built-in BART rule
  example.
* Remove Hatch from runtime dependencies.

## v0.1.2

* Define `PolicyEngine` and `Rule` classes
* Add `BartLargeTextRule` as first core rule for text analysis
* Add `custom_guard_rule.py` as example of how to use a user defined `Rule`
* Add `standard_guard_rule.py` as example of how to use a core `Rule`

## v0.1.1

* Refactoring import of `TawalaClient` from official package

## v0.1.0

* Setup `TawalaClient` class
* Define main repositories and types to communicate with Tawala platform