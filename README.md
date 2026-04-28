# 4d Digital Praxinoscope

## Architecture Summary

### Getting Started
The main server is located at softdev@praxinoscope-server.local (default dpea password)

### Components

* **Node.js Server** (`server/server.js`)
    * **Central Hub:** Receives animation frames (8 PNG images) via `POST /upload`.
    * **Queue Management:** Manages a queue of animation batches.
    * **Communication:** Broadcasts images to display clients via **WebSocket**.
    * **Admin Panel:** Serves a UI at `/admin` for queue management.

* **Rust Drawing App** (`src/main.rs`)
    * **Animation Editor:** 8-frame animation editor with **onion skinning**.
    * **Input Handling:** Custom touchscreen input handling via `input` devices.
    * **Export:** Exports frames to the server.
    * **Display:** Runs fullscreen on specified monitors.

* **Electron Display Client** (`display_client/main.js`)
    * **Environment:** Runs on Raspberry Pis.
    * **Connection:** Connects to server via WebSocket.
    * **Logic:** Displays 2 frames per Pi (based on `~/.config/id` file).
    * **Reliability:** Auto-reconnects on disconnection.

* **Python Launcher** (`start.py`)
    * **Orchestration:** Maps touchscreens to monitors and launches drawing apps.

## Usage

Start Node.js server:
```
npm start
```

Start Rust drawing apps:
```
cargo run --release
```

Sync new code to drawing clients:
```
./sync.sh
```

## Some Notes

### Starting Apps on Login

There are two systemctl services which allow the computer to run the apps on startup. These are located in `/etc/systemd/system/npm-start.service` and `/etc/systemd/system/python-start.service`.

The `npm-start` services runs the `server.sh` bash script, which simply runs the backend server, while the `python-start` services starts the Python monitor mapping script in `start.py`.
If you have any issues, check the logs like so:

```
journalctl -u npm-start -b # or python-start
```


### Disabling Touch Gestures
A common issue with the drawing app setup is that swiping with 3 fingers will result in the app panel opening and an exploded view of the open apps on the computer, similar to pressing the Super key on the computer. I installed a gnome-extension to disable these gestures.

```bash
~ » gnome-extensions enable disable-gestures-2021@verycrazydog.gmail.com
```
This didn't actually work, for reasons untold. This implementation is left as an exercise to future years. (In particular, it seemed to disable touch events).


### TODO
- [x] User instructions for tapping screens in order to register devices
- [ ] Verification for resetting all frames
- [ ] Saving frames to edit later
- [ ] Auto-boot main computer
- [ ] Fix screen 8
- [ ] Ability to reset app without restarting computer
- [ ] flip frames horizontally for mirror effect
- [ ] increase mirror size
- [ ] grease slip ring bearing
- [ ] investigate incorporating an already existing drawing app such as Krita