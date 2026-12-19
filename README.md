# Counting regression detections in minimum-request REST test suites

This artifact reproduces the six original archive comparisons from numerical incidence matrices. It covers the minimum request count, number of optimal suites, full score distribution, mean, equal-score exchange, loss decomposition, cost of recovering all detections and number of starting suites extendible to that cost by additions alone. All calculations run locally with the Python standard library. Python 3.12 was used for verification.

## Reproduce

Extract this directory and run these commands from its root on Linux.

    sha256sum -c SHA256SUMS
    python3 -IB core.py > observed.txt
    diff -u expected.txt observed.txt

An empty diff indicates agreement. The script reads only the two JSON matrices. No service, credentials, installation, or network access is needed.

## Read the data

Each service has independent groups of rows. A row is a whole test for Healthchecks, Kinto and Redmine or a test file for the three RESTestBench reference suites. Each row has a synthetic identifier, a positive request cost on healthy code and its item numbers. An item represents a method, route and response status within its group. Item numbers are local to the group. Each nonempty entry in hits lists rows that detected one edit. Different edits can have the same detectors. Only edits with a recorded detection are included. Keep every item at least once and minimize total cost. Each distinct row subset counts once.

For Healthchecks, 219 edits have a detector. Each is attainable at the minimum of 86 requests. At most 196 fit together and the worst choice keeps 138. Keeping all 219 takes at least 98 requests. The histogram maps each score to the number of minimum suites attaining it. Equal-score exchange counts detections lost on average between two independently drawn suites conditional on equal scores.

## Limits

These are retrospective projections. The artifact tests the numerical analysis conditional on the matrices. It does not reconstruct the original trials, historical bug replays, timing runs, or additional Cosmic Ray samples. No service or benchmark source, test names, routes, edit text, local logs, private correspondence or manuscript is included. The benchmark matrices describe observations on the human reference suites from RESTestBench (Kogler et al.). See the paper for provenance and eligibility.
