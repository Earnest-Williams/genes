#!/usr/bin/env python3
"""census_console.py — Stdin/Stdout REPL Client for the Census API.

Supports plain text commands with argument parsing (using shlex for quotes)
or raw JSON command inputs, returning beautifully formatted JSON outputs.
"""
import sys
import json
import shlex
import os
from census_api import CensusAPI

def print_help():
    print("""
Census Office Protocol REPL Console
==================================
Type commands below. Arguments can contain spaces if enclosed in quotes.
You can also enter raw JSON commands directly (e.g., starts with '{').

Available Commands:
-------------------
help                           Show this help message.
state.summary                  General stats, population, recent events.
ledger.list                    List all rows in the spreadsheet ledger.
ledger.filter [args...]        Filter ledger. Examples:
                                 ledger.filter risk=High,Critical
                                 ledger.filter magic=true surname="Ar Heol"
                                 ledger.filter status=Watched has_evidence=cradle
case.get <id>                  Get full dossier on an individual.
case.note <id> "<note>"        Append literal evidence note to a case.
case.action <id> <action>      Apply official action (Monitor, Quiet_Test, Seal, Recruit).
lineage.get "<surname>"        Get full family breakdown and suggestions.
lineage.list                   List family summary cards (Lineage Ledger).
suspects.list                  Get auto-flagged cases with risk reasons.
sim.advance [years]            Advance generations (default: 1 year).
archive.save [filepath]        Save current village to JSON (default: census_archive.json).
archive.load [filepath]        Load village from JSON (default: census_archive.json).
llm.observe                    Compact observation packet for LLM reasoning.
exit / quit                    Exit the console.
""")

def main():
    print("Initializing Census Office Protocol Console...")
    api = CensusAPI()
    
    # Check if a village was generated or loaded
    pop_len = len(api.village.population)
    print(f"Active Census Ledger: '{api.village.name}' ({pop_len} individuals, Gen {api.village.generation})")
    print("Type 'help' to list commands, or 'exit' to quit.\n")
    
    while True:
        try:
            line = input("census> ").strip()
            if not line:
                continue
                
            # Exit conditions
            if line.lower() in ("exit", "quit"):
                print("Exiting Census Console. Goodbye.")
                break
                
            # If input is a raw JSON payload, parse and execute directly
            if line.startswith("{"):
                try:
                    payload = json.loads(line)
                    cmd = payload.get("command")
                    params = payload.get("params", {})
                    if not cmd:
                        print(json.dumps({"ok": False, "error": "Missing 'command' field in JSON input."}, indent=2))
                        continue
                    resp = api.execute(cmd, params)
                    print(json.dumps(resp, indent=2))
                except json.JSONDecodeError as je:
                    print(json.dumps({"ok": False, "error": f"Invalid JSON input: {str(je)}"}, indent=2))
                continue

            # Parse plain text command
            try:
                tokens = shlex.split(line)
            except ValueError as ve:
                print(json.dumps({"ok": False, "error": f"Command parsing error (check quotes): {str(ve)}"}, indent=2))
                continue
                
            if not tokens:
                continue
                
            cmd = tokens[0]
            
            if cmd == "help":
                print_help()
                continue
                
            params = {}
            
            # Map plain commands to API executes
            if cmd == "state.summary":
                pass
            elif cmd == "ledger.list":
                pass
            elif cmd == "ledger.filter":
                for token in tokens[1:]:
                    if '=' in token:
                        k, v = token.split('=', 1)
                        # Parse value types
                        if ',' in v:
                            params[k] = [x.strip() for x in v.split(',')]
                        elif v.lower() == 'true':
                            params[k] = True
                        elif v.lower() == 'false':
                            params[k] = False
                        else:
                            params[k] = v
                    else:
                        print(json.dumps({"ok": False, "error": f"ledger.filter arguments must be key=value format. Got '{token}'"}, indent=2))
                        cmd = None
                        break
                if cmd is None:
                    continue
            elif cmd == "case.get":
                if len(tokens) < 2:
                    print(json.dumps({"ok": False, "error": "Usage: case.get <id>"}, indent=2))
                    continue
                params = {"id": tokens[1]}
            elif cmd == "case.note":
                if len(tokens) < 3:
                    print(json.dumps({"ok": False, "error": "Usage: case.note <id> \"<note>\""}, indent=2))
                    continue
                params = {"id": tokens[1], "note": tokens[2]}
            elif cmd == "case.action":
                if len(tokens) < 3:
                    print(json.dumps({"ok": False, "error": "Usage: case.action <id> <action>"}, indent=2))
                    continue
                params = {"id": tokens[1], "action": tokens[2]}
            elif cmd == "lineage.get":
                if len(tokens) < 2:
                    print(json.dumps({"ok": False, "error": "Usage: lineage.get \"<surname>\""}, indent=2))
                    continue
                params = {"surname": tokens[1]}
            elif cmd == "lineage.list":
                pass
            elif cmd == "suspects.list":
                pass
            elif cmd == "sim.advance":
                years = 1
                if len(tokens) > 1:
                    try:
                        years = int(tokens[1])
                    except ValueError:
                        print(json.dumps({"ok": False, "error": f"Years parameter must be integer. Got '{tokens[1]}'"}, indent=2))
                        continue
                params = {"years": years}
            elif cmd == "archive.save":
                if len(tokens) > 1:
                    params = {"filepath": tokens[1]}
            elif cmd == "archive.load":
                if len(tokens) > 1:
                    params = {"filepath": tokens[1]}
            elif cmd == "llm.observe":
                pass
            else:
                print(json.dumps({"ok": False, "error": f"Unknown command: '{cmd}'. Type 'help' for options."}, indent=2))
                continue
                
            resp = api.execute(cmd, params)
            print(json.dumps(resp, indent=2))
            
        except (KeyboardInterrupt, EOFError):
            print("\nExiting Census Console. Goodbye.")
            break

if __name__ == "__main__":
    main()
