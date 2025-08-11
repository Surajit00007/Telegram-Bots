# ======================
# webapp.py - Flask app serving the Telegram Mini App pages + Watch Party sync (Socket.IO)
# ======================
"""
Flask app that serves a simple Web App (Telegram Mini App) for:
- Showing movie details and streaming links
- Watch Party: create/join a room; basic sync via Socket.IO

NOTE: Telegram Web Apps are opened via InlineKeyboardButton(..., web_app=WebAppInfo(url=...))
Serve this app on https://yourdomain/... and set that URL in the InlineKeyboardButton.
"""
import os
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit, join_room, leave_room
import uuid

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv("FLASK_SECRET", "devsecret")
socketio = SocketIO(app, cors_allowed_origins="*")

# Load environment variables
from dotenv import load_dotenv
import os

load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TMDB_API_KEY = os.getenv("TMDB_API_KEY")


# In-memory room state (for demo only). Use Redis in prod.
rooms = {}  # room_id -> {hosts, users, position, paused}

@app.route("/")
def index():
    return "Mood-Based Movie Matchmaker Mini App is running."

@app.route("/watchparty/<room_id>")
def watchparty_page(room_id):
    # In real app render a nice HTML/JS that uses Telegram Web App JS API and Socket.IO
    return f"""
    <!doctype html>
    <html>
    <head><title>Watch Party {room_id}</title></head>
    <body>
      <h2>Watch Party: {room_id}</h2>
      <div id="status">Connecting...</div>
      <button id="join">Join Party</button>
      <button id="play">Play</button>
      <button id="pause">Pause</button>
      <script src="https://cdn.socket.io/4.5.4/socket.io.min.js"></script>
      <script>
        const socket = io();
        const room = "{room_id}";
        document.getElementById("join").onclick = () => {{
          socket.emit("join_room", {{room}});
        }};
        document.getElementById("play").onclick = () => {{
          socket.emit("control", {{room, action:"play", position:0}});
        }};
        document.getElementById("pause").onclick = () => {{
          socket.emit("control", {{room, action:"pause", position:0}});
        }};
        socket.on("status", d => {{
          document.getElementById("status").innerText = JSON.stringify(d);
        }});
      </script>
    </body>
    </html>
    """

@app.route("/create_room", methods=["POST"])
def create_room():
    data = request.json or {}
    movie_id = data.get("movie_id")
    host = data.get("host", "guest")
    room_id = str(uuid.uuid4())[:8]
    rooms[room_id] = {"movie_id": movie_id, "host": host, "users": [], "position": 0.0, "paused": True}
    return jsonify({"room_id": room_id, "url": f"/watchparty/{room_id}"})

# SocketIO events
@socketio.on("join_room")
def on_join(data):
    room = data.get("room")
    user = request.args.get("user", "anon")
    join_room(room)
    rooms.setdefault(room, {"users": [], "position": 0.0, "paused": True})
    rooms[room]["users"].append(user)
    emit("status", {"room": room, "room_state": rooms[room]}, to=room)

@socketio.on("control")
def on_control(data):
    room = data.get("room")
    action = data.get("action")
    pos = data.get("position", 0.0)
    if room in rooms:
        rooms[room]["position"] = pos
        rooms[room]["paused"] = (action != "play")
    emit("status", {"room": room, "room_state": rooms[room], "action_from": "host"}, to=room)

if __name__ == "__main__":
    socketio.run(app, host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
