#!/usr/bin/env python3
"""
One-shot: desarchiva todos los leads cuyo archive_time sea del 2026-12-01.
Registra cada lead desarchivado en unarchive_dec1_log.json.
"""

import json
import os
import requests
import time

API_TOKEN = os.environ["PIPEDRIVE_API_TOKEN"]
BASE_URL = "https://slang.pipedrive.com/api/v1"

TARGET_DATE = "2026-12-01"

request_count = 0
window_start = time.time()


def rate_limit():
    global request_count, window_start
    request_count += 1
    if request_count >= 80:
        elapsed = time.time() - window_start
        if elapsed < 10:
            time.sleep(10 - elapsed + 0.5)
        request_count = 0
        window_start = time.time()


def api_get(endpoint, params=None):
    rate_limit()
    p = {"api_token": API_TOKEN}
    if params:
        p.update(params)
    r = requests.get(f"{BASE_URL}/{endpoint}", params=p, timeout=30)
    r.raise_for_status()
    return r.json()


def api_patch(endpoint, data):
    rate_limit()
    r = requests.patch(
        f"{BASE_URL}/{endpoint}",
        params={"api_token": API_TOKEN},
        json=data,
        timeout=30,
    )
    r.raise_for_status()
    return r.json()


def get_all_archived_leads():
    leads = []
    start = 0
    while True:
        resp = api_get("leads", {"archived_status": "archived", "limit": 500, "start": start})
        data = resp.get("data") or []
        leads.extend(data)
        pagination = resp.get("additional_data", {}).get("pagination", {})
        if pagination.get("more_items_in_collection"):
            start = pagination["next_start"]
        else:
            break
    return leads


def main():
    print(f"Obteniendo todos los leads archivados...")
    all_archived = get_all_archived_leads()
    print(f"Total archivados: {len(all_archived)}")

    targets = [
        l for l in all_archived
        if (l.get("update_time") or "")[:10] == TARGET_DATE
    ]
    print(f"Leads archivados con update_time = {TARGET_DATE}: {len(targets)}")

    log = []
    unarchived = 0
    errors = 0

    for lead in targets:
        lead_id = lead["id"]
        title = lead.get("title", "?")
        archive_time = lead.get("archive_time", "?")
        print(f"  Desarchivando '{title}' ({lead_id}) — archive_time: {archive_time}")
        try:
            api_patch(f"leads/{lead_id}", {"is_archived": False})
            log.append({"id": lead_id, "title": title, "archive_time": archive_time, "status": "ok"})
            unarchived += 1
        except Exception as e:
            print(f"    ERROR: {e}")
            log.append({"id": lead_id, "title": title, "archive_time": archive_time, "status": f"error: {e}"})
            errors += 1

    with open("unarchive_dec1_log.json", "w") as f:
        json.dump(log, f, indent=2, ensure_ascii=False)

    print(f"\nResumen: {unarchived} desarchivados, {errors} errores")
    print(f"Log guardado en unarchive_dec1_log.json")


if __name__ == "__main__":
    main()
