# Agama SLI and SLO Documentation

This document defines the service level indicators (SLIs) and service level objectives (SLOs) for Agama. The Grafana Main dashboard implements the indicators using HAProxy request logs stored in Loki.

## Measurement source

Agama requests enter the HAProxy `agama` frontend on port 88. Both HAProxy instances use the log format `%ST %Tr`, where `%ST` is the HTTP response status and `%Tr` is the server response time in milliseconds, measured until response headers are received. Alloy collects these logs and sends them to Loki with `job="agama"` and `service="haproxy"`.

A valid recorded event is a log line containing an HTTP status from 100 to 599 followed by an integer timing value. Monitoring endpoints and HAProxy statistics logs are excluded by the log selector and format filter. Requests through other paths are not included.

All three compliance indicators use a rolling 30-day window and report percentages. If there are no valid recorded events, the result is NO DATA, not 100%. A zero successful-event count with a nonzero denominator produces 0%.

## User Journey 1: Open the main Agama page

A user opens Agama to view the application and its existing items.

**SLI type:** Availability.

**Specification:** The proportion of recorded Agama HTTP responses with a 2xx or 3xx status. The implementation measures the whole Agama frontend, not only the main page, because the logs do not include request paths.

**SLO:** At least 99% over a rolling 30-day window.

**Grafana panel:** Agama Availability SLI · 30d

```logql
100 * ((sum(count_over_time({job="agama",service="haproxy"} |~ `^[23][0-9]{2} -?[0-9]+$` [30d]))) or vector(0)) / (sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-5][0-9]{2} -?[0-9]+$` [30d])) > 0)
```

Thresholds: red below 99%; green at or above 99%.

## User Journey 2: Use the Agama application

A user views, adds or updates an item and expects a timely response.

**SLI type:** Latency.

**Specification:** The proportion of valid recorded events whose HAProxy server response time is between 0 and 500 ms inclusive. Negative timings remain in the denominator but are not successful events. HTTP error responses can meet the latency criterion independently of their status.

**SLO:** At least 95% over a rolling 30-day window.

**Grafana panel:** Agama Latency SLI · 30d

```logql
100 * ((sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-5][0-9]{2} ([0-9]{1,2}|[1-4][0-9]{2}|500)$` [30d]))) or vector(0)) / (sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-5][0-9]{2} -?[0-9]+$` [30d])) > 0)
```

Thresholds: red below 95%; green at or above 95%.

## Additional SLI: Reliability / Error rate

A user interacts with Agama and expects requests to complete without server errors.

**Specification:** The proportion of valid recorded events with HTTP status 100–499 (no HTTP 5xx response). Client errors are included in the non-5xx numerator but not in the availability numerator.

**SLO:** At least 99% over a rolling 30-day window.

**Grafana panel:** Agama Reliability SLI · 30d

```logql
100 * ((sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-4][0-9]{2} -?[0-9]+$` [30d]))) or vector(0)) / (sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-5][0-9]{2} -?[0-9]+$` [30d])) > 0)
```

Thresholds: red below 99%; green at or above 99%.

## Diagnostic metric: Mean latency

**Grafana panel:** Agama Mean Latency · 10m

The arithmetic mean of nonnegative HAProxy server response times over the last 10 minutes, in milliseconds. This is informational and has no SLO compliance threshold.

```logql
sum(sum_over_time({job="agama",service="haproxy"} | regexp `^[1-5][0-9]{2} (?P<latency>[0-9]+)$` | unwrap latency | __error__="" [10m])) / sum(count_over_time({job="agama",service="haproxy"} |~ `^[1-5][0-9]{2} [0-9]+$` [10m]))
```

## Implementation status and limitations

All four queries are implemented in `roles/grafana/files/main.json`. The HAProxy frontend log format is configured in the HAProxy role and log collection in the Alloy configuration.

- Availability is based on recorded HTTP responses, not continuous external uptime. Connection failures before HAProxy receives a request, unrecorded requests and status codes outside 100–599 are excluded.
- `%Tr` measures server response time, not complete end-to-end client latency or full response download time.
- The 30-day queries use only retained and collected logs. VM recreation, log loss or monitoring downtime can reduce actual coverage. A green panel does not prove a full 30 days of compliance.
- Mean latency does not establish the percentage of requests meeting the 500 ms target.

During the December 14, 2026 failure tests, stopping the primary MySQL server produced an HTTP 500 response and the availability and non-5xx indicators decreased. After recovery, Agama returned HTTP 200 again. The updated dashboard displayed availability and reliability of 99.73%, latency compliance of 100.00%, and mean server response time of 49.1 ms in the observed screenshot. These are point-in-time results over available data, not a full-period compliance report.
