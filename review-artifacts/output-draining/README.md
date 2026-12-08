# Output draining check

This probe checks the final output-drain path in in-toto PR 961. It waits for each real, bounded child process to complete before returning from Popen. The reader therefore sees all output only after the child has exited, rather than depending on how the operating system schedules the reader and writer.

The base is e352b43ad7cb8915d84c36d791aa61346152a0a3; the reviewed head is 8d3996cd3638b1315486593de4094d09fe7ced6b. Five cases truncate on the base and pass on the head. Four controls pass on both, including a separate live-child timeout test without the Popen wrapper. The probe compares both returned and duplicated output, not just its length.

Install the checkout and its dependencies in a Python environment. From that checkout, run the probe with Python UTF-8 mode enabled:

```sh
python -X utf8 review-artifacts/output-draining/probe.py .
```

Set PYTHONUTF8=1 as well so spawned Python processes use the same encoding. The probe also accepts the path to a separate checkout as its sole argument; this was used to test the base and head with the same harness.

The recorded runs used Python 3.11.9 on Windows. This does not cover the full project suite, interactive commands, other encodings or all supported platforms. The existing TestSubprocess and TestLinkCmdExecTimeout classes were also run separately on the head: five tests passed.
