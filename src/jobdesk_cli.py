"""Local command-line views over the same application service as MCP."""
import argparse
import json
import sys
from application_service import Posting, check_listing, get_preferences, refresh_and_screen, screen_jobs

def main():
    parser = argparse.ArgumentParser(prog="jobdesk")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("preferences").add_argument("operation", choices=["show"])
    commands.add_parser("check").add_argument("url")
    plan = commands.add_parser("plan")
    plan.add_argument("--explain", action="store_true", help="Include evaluated filters and their source")
    args = parser.parse_args()
    if args.command == "preferences":
        result = get_preferences()
    elif args.command == "check":
        result = check_listing(args.url)
    else:
        data = json.load(sys.stdin)
        rules = data.get("rules", {})
        if "urls" in data:
            result = refresh_and_screen(data["urls"], data.get("facts_by_url"), rules)
        else:
            result = screen_jobs([Posting.model_validate(p) for p in data["postings"]], rules)
        if args.explain:
            from application_service import merge_section, Rules
            base = Rules.model_validate(get_preferences()["filters"])
            effective = merge_section(base, rules).model_dump()
            result = {"postings": result, "filters": {k:{"value":v,"source":"run" if k in rules else "profile/default"}
                                                       for k,v in effective.items()}}
    print(json.dumps(result, ensure_ascii=False, indent=2, default=str))

if __name__ == "__main__":
    main()
