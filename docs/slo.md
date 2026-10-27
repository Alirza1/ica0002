# Agama SLI and SLO Documentation

This document describes important user journeys for the Agama application and defines Service Level Indicators (SLIs) and Service Level Objectives (SLOs) for availability and latency.

## User Journey 1: Open the main Agama page

User Journey:

A user opens the main Agama page to view the application and the list of existing items.

SLI Type:

Availability

SLI Specification:

An event is an HTTP request to the main Agama page.

A successful event is a valid request that returns an HTTP 2xx or 3xx status code.

Requests to monitoring services such as Prometheus and Grafana are not counted as valid Agama events.

The availability SLI is calculated as:

`successful valid requests / all valid requests`

SLI Implementations:

Nginx access logs are used to record requests to the Agama application.

The logs are collected by Alloy and stored in Loki.

The availability can be calculated in Grafana with a LogQL query based on the HTTP status code.

SLO:

At least 99% of valid requests to the main Agama page should return an HTTP 2xx or 3xx response during a 30-day measurement window.

---

## User Journey 2: Use the Agama application

User Journey:

A user opens the Agama application and performs normal actions such as viewing, adding, or updating an item.

SLI Type:

Latency

SLI Specification:

An event is a valid HTTP request handled by the Agama application.

A successful event is a request that completes within 500 ms.

Only valid Agama requests are included. Requests to Prometheus, Grafana, and other monitoring endpoints are excluded.

The latency SLI is calculated as:

`valid requests completed within 500 ms / all valid requests`

SLI Implementations:

Nginx is configured with a separate access log for Agama requests.

The log records the request status and request processing time.

Alloy reads this log and sends it to Loki.

Grafana uses LogQL queries to calculate the average request latency and the proportion of requests that meet the latency target.

SLO:

At least 95% of valid Agama requests should complete within 500 ms during a 30-day measurement window.

---

## Additional SLI: Error rate

User Journey:

A user interacts with the Agama application and expects requests to complete without server errors.

SLI Type:

Reliability / Error rate

SLI Specification:

An event is a valid request to Agama.

A successful event is a request that does not return an HTTP 5xx response.

The SLI is calculated as:

`requests without 5xx responses / all valid requests`

SLI Implementations:

HTTP response codes are recorded in the dedicated Nginx Agama access log.

The log is collected by Alloy, stored in Loki, and queried in Grafana.

SLO:

At least 99% of valid Agama requests should complete without an HTTP 5xx response during a 30-day measurement window.
