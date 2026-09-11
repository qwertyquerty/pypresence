# Some games built on Valve's Source/Source 2 engines (Counter-Strike 2,
# CS:GO, Team Fortress 2...) can push live game state (map, score, round,
# health, etc.) to a local HTTP endpoint via a feature called "Game
# State Integration" (GSI). This example receives that data and turns it
# into a Discord Rich Presence update — useful any time you want to show
# something more specific than "Playing <game>".
#
# To try this with Counter-Strike 2, drop a .cfg file like this one into
# the game's cfg folder (see Valve's GSI docs for the full format):
#
#   "Rich Presence"
#   {
#       "uri" "http://127.0.0.1:3000"
#       "timeout" "5.0"
#       "data" { "map" "1" "player_state" "1" }
#   }
#
# A full, production-ready version of this idea (with per-mode round
# counts, map icons, and more) lives at:
# https://github.com/openl32dll/cs2-discord-rpc

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pypresence import Presence

CLIENT_ID = "64567352374564"  # Put your Client ID here, this is a fake ID
GSI_HOST, GSI_PORT = "127.0.0.1", 3000

rpc = Presence(CLIENT_ID)
rpc.connect()

latest_state = {}


class GSIHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # silence the default request logging

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        latest_state.update(json.loads(self.rfile.read(length) or b"{}"))
        self.send_response(200)
        self.end_headers()


# Run the GSI receiver in the background so the main thread is free to
# push updates to Discord on its own schedule.
server = ThreadingHTTPServer((GSI_HOST, GSI_PORT), GSIHandler)
threading.Thread(target=server.serve_forever, daemon=True).start()

while True:
    map_info = latest_state.get("map", {})
    map_name = map_info.get("name")

    if map_name:
        rpc.update(
            details=f"Playing on {map_name}",
            state=f"Mode: {map_info.get('mode', 'unknown')}",
            large_image=map_name,  # matches an Art Asset key you upload in the Dev Portal
        )
    else:
        rpc.clear()  # no map yet (e.g. still in the main menu)

    time.sleep(5)
