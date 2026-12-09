Goal: Skip deleted paths when the test hygiene scan collects files in diff mode
Reason: A change that removes a test listed the removed path, the scan reported it as missing and exited non-zero
Reference: operator request, iterate --autonomous
