#!/usr/bin/env python3
import argparse
import os
import sys
import json
import boto3
from botocore.config import Config

ACTIVE_STATES = {"ACTIVE", "CONNECTED", "ACTIVATING", "PENDING_CLIENT_RECONNECTION", "RECONNECTING"}  # sessions that actually occupy capacity

def boto3_clients(profile: str | None, region: str | None):
    session_kwargs = {}
    if profile:
        session_kwargs["profile_name"] = profile
    sess = boto3.Session(**session_kwargs)
    # Prefer explicit region flag, else env/session default
    region_name = region or os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or sess.region_name
    if not region_name:
        raise SystemExit("No AWS region configured. Use --region or set AWS_REGION.")
    cfg = Config(retries={"max_attempts": 10, "mode": "standard"})
    gfs = sess.client("gameliftstreams", region_name=region_name, config=cfg)
    return gfs, region_name

def count_active_sessions(gfs, stream_group_id: str) -> int:
    """Count sessions in ACTIVE or CONNECTED via GLS APIs (no CloudWatch)."""
    total = 0
    kwargs = {"Identifier": stream_group_id}
    while True:
        resp = gfs.list_stream_sessions(**kwargs)
        sessions = resp.get("Items", [])  # API returns "Items" not "StreamSessions"
        for s in sessions:
            status = s.get("Status")
            if status in ACTIVE_STATES:
                total += 1
        nt = resp.get("NextToken")
        if not nt:
            break
        kwargs["NextToken"] = nt
    return total

def normalize_capacity_for_stream_class(desired: int, stream_class: str | None) -> int:
    """'high' classes must be even; 'ultra' can be any non-negative int."""
    desired = max(0, int(desired))
    if (stream_class or "").lower().endswith("high"):
        if desired % 2 != 0:
            desired += 1
    return desired

def pretty(obj):
    return json.dumps(obj, indent=2, default=str)

def main():
    ap = argparse.ArgumentParser(description="Scale GLS AlwaysOn to active_sessions + buffer.")
    ap.add_argument("--stream-group-id", default="sg-2XbXmy9vu", help="Stream group ID (default hardcoded).")
    ap.add_argument("--primary-location", default="us-east-1", help="Location whose AlwaysOn we set.")
    ap.add_argument("--buffer", type=int, default=2, help="Buffer to add on top of active sessions.")
    ap.add_argument("--set-capacity", type=int, help="Override: set AlwaysOn to this exact value (ignores active sessions + buffer).")
    ap.add_argument("--apply", action="store_true", help="If set, apply UpdateStreamGroup. Otherwise dry-run.")
    ap.add_argument("--profile", help="AWS profile to use (optional).")
    ap.add_argument("--region", help="AWS region to use (optional).")
    args = ap.parse_args()

    gfs, region_used = boto3_clients(args.profile, args.region)

    # Discover stream group (to learn stream class & existing locations)
    sg = gfs.get_stream_group(Identifier=args.stream_group_id)
    stream_class = sg.get("StreamClass")
    loc_cfgs = sg.get("LocationConfigurations") or []
    existing_locations = [lc.get("LocationName") for lc in loc_cfgs if lc.get("LocationName")]

    # 1) Count active sessions
    active_sessions = count_active_sessions(gfs, args.stream_group_id)

    # 2) Compute target
    if args.set_capacity is not None:
        raw_target = args.set_capacity
        target = normalize_capacity_for_stream_class(raw_target, stream_class)
        capacity_mode = "manual_override"
    else:
        raw_target = active_sessions + args.buffer
        target = normalize_capacity_for_stream_class(raw_target, stream_class)
        capacity_mode = "auto_scaling"

    plan = {
        "region": region_used,
        "stream_group_id": args.stream_group_id,
        "stream_class": stream_class,
        "existing_locations": existing_locations,
        "active_sessions": active_sessions,
        "buffer": args.buffer,
        "capacity_mode": capacity_mode,
        "raw_target": raw_target,
        "computed_target_always_on": target,
        "primary_location": args.primary_location,
    }
    print("Plan (dry run unless --apply):")
    print(pretty(plan))

    if not args.apply:
        print("\n[DRY-RUN] No changes made. Use --apply to perform UpdateStreamGroup.")
        return 0

    # 3) Apply to primary location only (leave others unchanged)
    update = {
        "Identifier": args.stream_group_id,
        "LocationConfigurations": [
            {"LocationName": args.primary_location, "AlwaysOnCapacity": target}
        ],
    }
    resp = gfs.update_stream_group(**update)
    print("\n[APPLIED] UpdateStreamGroup response:")
    print(pretty(resp))
    return 0

if __name__ == "__main__":
    sys.exit(main())
