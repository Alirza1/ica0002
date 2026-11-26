
import json
import copy
from pathlib import Path

path = Path("roles/grafana/files/main.json")
backup = path.with_suffix(".json.bak")

data = json.loads(path.read_text())
spec = data["spec"]

elements = spec["elements"]
items = spec["layout"]["spec"]["items"]

# Preserve the original dashboard.
if not backup.exists():
    backup.write_text(path.read_text())

# Reuse the existing Prometheus panel configuration.
template = elements["panel-1"]

metrics = [
    ("HAProxy Up", "haproxy_up"),
    ("HAProxy Backends", "haproxy_server_up"),
    ("Keepalived Up", "keepalived_up"),
    ("Keepalived VRRP State", "keepalived_vrrp_state"),
]

hosts = ["Alirza1-1", "Alirza1-2"]

# Place new panels below all existing panels.
next_y = max(
    (item["spec"]["y"] + item["spec"]["height"]
     for item in items),
    default=0,
)

next_id = max(
    (element["spec"].get("id", 0)
     for element in elements.values()
     if element.get("kind") == "Panel"),
    default=0,
) + 1

created = 0

for row, (title, metric) in enumerate(metrics):
    for col, host in enumerate(hosts):
        panel_title = f"{title} - {host}"

        # Prevent duplicate panels if the script is run again.
        if any(
            e.get("spec", {}).get("title") == panel_title
            for e in elements.values()
        ):
            continue

        key = f"panel-{next_id}"
        panel = copy.deepcopy(template)

        panel["spec"]["id"] = next_id
        panel["spec"]["title"] = panel_title

        query_group = panel["spec"]["data"]["spec"]
        query = copy.deepcopy(query_group["queries"][0])

        query_spec = query["spec"]["query"]["spec"]
        query_spec["expr"] = (
            f'{metric}{{instance="{host}:'
            f'{9101 if metric.startswith("haproxy") else 9165}"}}'
        )
        query_spec["legendFormat"] = "{{svname}}" if metric == "haproxy_server_up" else "{{instance}}"
        query_spec["instant"] = False
        query_spec["range"] = True

        query["spec"]["refId"] = "A"
        query_group["queries"] = [query]
        query_group["transformations"] = []

        # Display the last metric value in the legend.
        viz = panel["spec"]["vizConfig"]["spec"]
        viz["options"]["legend"]["calcs"] = ["lastNotNull"]
        viz["options"]["legend"]["displayMode"] = "table"

        elements[key] = panel

        items.append({
            "kind": "GridLayoutItem",
            "spec": {
                "x": col * 12,
                "y": next_y + row * 8,
                "width": 12,
                "height": 8,
                "element": {
                    "kind": "ElementReference",
                    "name": key,
                },
            },
        })

        print(f"Added: {panel_title}")
        next_id += 1
        created += 1

path.write_text(json.dumps(data, indent=2) + "\n")

print(f"\nCreated {created} panels")
print(f"Total panels: {len(elements)}")
print(f"Backup: {backup}")
