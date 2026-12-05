
import json
import copy
import shutil
from pathlib import Path

dashboard_path = Path("roles/grafana/files/main.json")
backup_path = Path("roles/grafana/files/main.json.lab14.bak")

with dashboard_path.open() as f:
    dashboard = json.load(f)

elements = dashboard["spec"]["elements"]
items = dashboard["spec"]["layout"]["spec"]["items"]

# Preserve the original dashboard before making changes.
if not backup_path.exists():
    shutil.copy2(dashboard_path, backup_path)

panels = [
    (
        "DNS Up - Primary",
        'bind_up{instance="Alirza1-2:9119"}',
    ),
    (
        "DNS Up - Secondary",
        'bind_up{instance="Alirza1-1:9119"}',
    ),
    (
        "DNS Queries - Primary",
        'sum(rate(bind_incoming_queries_total{instance="Alirza1-2:9119"}[5m]))',
    ),
    (
        "DNS Queries - Secondary",
        'sum(rate(bind_incoming_queries_total{instance="Alirza1-1:9119"}[5m]))',
    ),
]

# Copy the working Grafana panel and layout structure.
panel_template = elements["panel-4"]
layout_template = next(
    item for item in items
    if item["spec"]["element"]["name"] == "panel-4"
)

existing_titles = {
    panel["spec"].get("title")
    for panel in elements.values()
}

next_id = max(
    panel["spec"].get("id", 0)
    for panel in elements.values()
) + 1

next_y = max(
    item["spec"]["y"] + item["spec"]["height"]
    for item in items
)

added = 0

for title, expression in panels:
    if title in existing_titles:
        print(f"Already exists: {title}")
        continue

    panel = copy.deepcopy(panel_template)
    panel["spec"]["id"] = next_id
    panel["spec"]["title"] = title

    panel["spec"]["data"]["spec"]["queries"][0]["spec"]["query"]["spec"]["expr"] = expression

    key = f"panel-{next_id}"
    elements[key] = panel

    layout = copy.deepcopy(layout_template)
    layout["spec"]["element"]["name"] = key
    layout["spec"]["x"] = 0 if added % 2 == 0 else 12
    layout["spec"]["y"] = next_y + (added // 2) * 8
    layout["spec"]["width"] = 12
    layout["spec"]["height"] = 8

    items.append(layout)

    print(f"Added: {title}")
    existing_titles.add(title)
    next_id += 1
    added += 1

with dashboard_path.open("w") as f:
    json.dump(dashboard, f, indent=2)
    f.write("\n")

print(f"Dashboard contains {len(elements)} panels.")
print(f"Backup: {backup_path}")
