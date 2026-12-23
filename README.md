# Documentation evidence audit

This static auditor compares Markdown statements with Python source calls
without executing inspected code. It recognizes supported library calls, their
import aliases, and conventionally named project functions. Results are
heuristic and should be reviewed in context.

Install with `python3 -m pip install .` and run:

```sh
gb-upn-validation-claim-audit audit /path/to/project
gb-upn-validation-claim-audit audit /path/to/project --json --verbose
python3 -m gb_upn_validation_claim_audit audit .
```

The root README and Markdown files under `docs` are examined, excluding fenced
blocks. Evidence confined to tests, examples, or fixtures produces a medium
severity finding; production evidence produces a high severity finding.

Finding identifiers:

```text
documented-gb-upn-validation-claim-false
documented-no-gb-upn-validation-claim-false
```

Use `--ignore` with comma-separated identifiers (repeatable) to suppress
findings. A clean audit exits 0, findings exit 1, and usage or read errors exit
2. `--version` prints the version.
