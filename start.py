import subprocess
import re
import os
import sys
import time
import select

try:
    import evdev
    from evdev import ecodes
except ImportError:
    print("The 'evdev' library is not installed. Please install it:")
    print("  pip install evdev")
    sys.exit(1)

try:
    import tkinter as tk
    from tkinter import font as tkfont
except ImportError:
    print("The 'tkinter' library is not available.")
    sys.exit(1)

import threading

ARTIST_TO_MONITOR_MAPPING = {
    1: "DP-3",
    2: "DP-2", 
    3: "DP-1",
    4: "DP-4"
}

DRAWING_APP_PATH = "/home/softdev/programming/project/target/release/drawing_app_egui"
NEEDS_SUDO_FOR_APP = True
TOUCH_LISTEN_TIMEOUT_SEC = 60

# Global reference for tkinter windows
tap_windows = {}
tk_root = None

def run_command(cmd, check=True, use_sudo=False, silent=False):
    full_cmd = ["sudo", "-S"] + cmd if use_sudo and os.geteuid() != 0 else cmd
    if not silent:
        print(f"Executing: {' '.join(full_cmd)}")
    try:
        result = subprocess.run(full_cmd, capture_output=True, text=True, check=check)
        return result.stdout.strip()
    except subprocess.CalledProcessError as e:
        print(f"Error executing: {' '.join(full_cmd)}")
        if e.stderr:
            print(f"Error: {e.stderr.strip()}")
        if check:
            sys.exit(1)
        return ""

def get_connected_monitors():
    monitors = {}
    try:
        xrandr_output = run_command(["xrandr"], silent=True)
    except:
        print("Error: Cannot run xrandr. Is X11 running?")
        return {}
    
    pattern = re.compile(r"(\S+) connected (?:primary )?(\d+)x(\d+)\+(\d+)\+(\d+)")
    for line in xrandr_output.splitlines():
        match = pattern.search(line)
        if match:
            name, width, height, x_offset, y_offset = match.groups()
            monitors[name] = {
                'width': int(width),
                'height': int(height), 
                'x_offset': int(x_offset),
                'y_offset': int(y_offset)
            }
    return monitors

def get_touchscreen_devices():
    touchscreens = []
    try:
        xinput_output = run_command(["xinput", "list"], silent=True)
    except:
        print("Error: Cannot run xinput")
        return []
    
    device_pattern = re.compile(r".*?([\w\s\-':]+?)\s+id=(\d+)\s+\[slave\s+pointer")
    for line in xinput_output.splitlines():
        match = device_pattern.search(line)
        if match:
            device_name = match.group(1).strip()
            xinput_id = match.group(2)
            try:
                props_output = run_command(["xinput", "list-props", xinput_id], silent=True)
                node_match = re.search(r"Device Node \((\d+)\):\s*\"(/dev/input/event\d+)\"", props_output)
                if node_match:
                    event_node = node_match.group(2)
                    udev_output = run_command(["udevadm", "info", "-q", "property", "-n", event_node], use_sudo=True, silent=True)
                    if "ID_INPUT_TOUCHSCREEN=1" in udev_output or "ID_INPUT_TABLET=1" in udev_output:
                        touchscreens.append({
                            'name': device_name,
                            'xinput_id': xinput_id,
                            'event_node': event_node
                        })
            except:
                continue
    return touchscreens

def create_tap_ui(monitors):
    """Create fullscreen 'Tap Here' windows on each monitor."""
    global tap_windows, tk_root
    
    tk_root = tk.Tk()
    tk_root.withdraw()  # Hide the root window
    
    tap_windows = {}
    
    for artist_num in range(1, 5):
        monitor_name = ARTIST_TO_MONITOR_MAPPING[artist_num]
        if monitor_name not in monitors:
            continue
            
        monitor_info = monitors[monitor_name]
        
        # Create a toplevel window for each monitor
        window = tk.Toplevel(tk_root)
        window.title(f"Artist {artist_num}")
        window.configure(bg='white')
        
        # Position and size to cover the entire monitor
        window.geometry(f"{monitor_info['width']}x{monitor_info['height']}+{monitor_info['x_offset']}+{monitor_info['y_offset']}")
        window.overrideredirect(True)  # Remove window decorations
        window.attributes('-topmost', True)
        
        # Create main frame with grid for centering
        frame = tk.Frame(window, bg='white')
        frame.pack(expand=True, fill='both')
        frame.grid_rowconfigure(0, weight=1)
        frame.grid_columnconfigure(0, weight=1)
        
        # Create label for "Tap Here" text (centered)
        label = tk.Label(
            frame,
            text=f"Artist {artist_num}\n\nTap Here",
            font=('Helvetica', 72, 'bold'),
            bg='white',
            fg='black',
            justify='center',
            anchor='center'
        )
        label.grid(row=0, column=0, sticky='nsew')
        
        # Create checkmark label (hidden initially, centered)
        checkmark = tk.Label(
            frame,
            text="✓",
            font=('Helvetica', 200, 'bold'),
            bg='green',
            fg='white',
            justify='center',
            anchor='center'
        )
        
        tap_windows[artist_num] = {
            'window': window,
            'frame': frame,
            'label': label,
            'checkmark': checkmark,
            'monitor_name': monitor_name,
            'completed': False
        }
    
    # Update the display
    tk_root.update()
    return tap_windows

def update_tap_ui_waiting(artist_num):
    """Update UI to show which artist should tap now."""
    global tap_windows, tk_root
    
    if tk_root is None:
        return
        
    for num, win_info in tap_windows.items():
        if win_info['completed']:
            continue
        if num == artist_num:
            # Highlight the current artist's screen
            win_info['frame'].configure(bg='#FFFFAA')  # Light yellow
            win_info['label'].configure(
                text=f"Artist {num}\n\nTAP NOW!",
                bg='#FFFFAA',
                fg='black'
            )
        else:
            # Dim other screens
            win_info['frame'].configure(bg='#CCCCCC')  # Gray
            win_info['label'].configure(
                text=f"Artist {num}\n\nWaiting...",
                bg='#CCCCCC',
                fg='#666666'
            )
    
    tk_root.update()

def update_tap_ui_complete(artist_num):
    """Update UI to show checkmark when artist has tapped."""
    global tap_windows, tk_root
    
    if tk_root is None or artist_num not in tap_windows:
        return
    
    win_info = tap_windows[artist_num]
    win_info['completed'] = True
    
    # Change background to green
    win_info['window'].configure(bg='green')
    win_info['frame'].configure(bg='green')
    win_info['label'].grid_forget()  # Hide the "Tap Here" text
    win_info['checkmark'].grid(row=0, column=0, sticky='nsew')  # Show checkmark (centered)
    
    tk_root.update()

def close_tap_ui():
    """Close all tap UI windows."""
    global tap_windows, tk_root
    
    if tk_root is None:
        return
    
    for win_info in tap_windows.values():
        try:
            win_info['window'].destroy()
        except:
            pass
    
    try:
        tk_root.destroy()
    except:
        pass
    
    tap_windows = {}
    tk_root = None

def wait_for_touch(touchscreens, timeout_sec):
    devices = {}
    fd_to_device = {}
    for ts in touchscreens:
        try:
            if not os.access(ts['event_node'], os.R_OK):
                continue
            device = evdev.InputDevice(ts['event_node'])
            devices[ts['event_node']] = device
            fd_to_device[device.fd] = ts
            while True:
                ready, _, _ = select.select([device.fd], [], [], 0)
                if not ready:
                    break
                for _ in device.read():
                    pass
        except:
            continue

    if not devices:
        print("No accessible touchscreen devices.")
        return None

    print(f"Listening for touch on {len(devices)} device(s)...")
    start_time = time.time()
    try:
        while time.time() - start_time < timeout_sec:
            remaining = timeout_sec - (time.time() - start_time)
            ready_fds, _, _ = select.select(list(fd_to_device.keys()), [], [], min(1.0, remaining))
            for fd in ready_fds:
                if fd in fd_to_device:
                    try:
                        for event in devices[fd_to_device[fd]['event_node']].read():
                            if (event.type == ecodes.EV_KEY and 
                                event.code in [ecodes.BTN_TOUCH, ecodes.BTN_STYLUS, ecodes.BTN_TOOL_PEN] and 
                                event.value == 1):
                                return fd_to_device[fd]
                    except:
                        continue
    finally:
        for device in devices.values():
            try:
                device.close()
            except:
                pass
    return None

def main():
    print("=== Touchscreen to Monitor Mapper ===")
    if not os.path.exists(DRAWING_APP_PATH):
        print(f"Error: Drawing app not found at {DRAWING_APP_PATH}")
        sys.exit(1)

    monitors = get_connected_monitors()
    print(f"Found {len(monitors)} connected monitor(s)")

    missing = [f"Artist {a} -> {ARTIST_TO_MONITOR_MAPPING[a]}" for a in ARTIST_TO_MONITOR_MAPPING if ARTIST_TO_MONITOR_MAPPING[a] not in monitors]
    if missing:
        print("Error: Missing monitors:")
        for m in missing:
            print(f"  {m}")
        print("Available monitors:", list(monitors.keys()))
        sys.exit(1)

    touchscreens = get_touchscreen_devices()
    print(f"Found {len(touchscreens)} touchscreen(s)")
    if not touchscreens:
        sys.exit(1)

    print("\nTouch Mapping Phase: Tap in order of Artist 1–4")
    
    # Create the tap UI on all monitors
    create_tap_ui(monitors)

    mappings = []
    available = list(touchscreens)
    for artist in range(1, 5):
        monitor = ARTIST_TO_MONITOR_MAPPING[artist]
        if not available:
            break
        print(f"\nArtist {artist} (Monitor: {monitor}) — Tap now...")
        
        # Update UI to highlight current artist
        update_tap_ui_waiting(artist)
        
        device = wait_for_touch(available, TOUCH_LISTEN_TIMEOUT_SEC)
        if device:
            print(f"Detected touch from: {device['name']}")
            
            # Update UI to show checkmark
            update_tap_ui_complete(artist)
            
            mappings.append({
                'artist_num': artist,
                'monitor_name': monitor,
                'monitor_info': monitors[monitor],
                'touchscreen': device
            })
            available.remove(device)
        else:
            print(f"No touch detected for Artist {artist}")

    if not mappings:
        close_tap_ui()
        print("No mappings created. Exiting.")
        sys.exit(1)

    print("\nFinal Mappings:")
    for m in mappings:
        print(f"  Artist {m['artist_num']}: {m['touchscreen']['name']} -> {m['monitor_name']}")

    # Remove topmost attribute so Rust apps can appear on top
    for win_info in tap_windows.values():
        try:
            win_info['window'].attributes('-topmost', False)
        except:
            pass
    if tk_root:
        tk_root.update()

    print("\nLaunching Applications...")
    launched = []
    for m in mappings:
        try:
            run_command(["xinput", "map-to-output", m['touchscreen']['xinput_id'], m['monitor_name']])
            cmd = [
                os.path.abspath(DRAWING_APP_PATH),
                "--input", m['touchscreen']['event_node'],
                "--x-offset", str(m['monitor_info']['x_offset']),
                "--invert"
            ]
            env = os.environ.copy()
            env["DISPLAY"] = os.environ.get("DISPLAY", ":0")
            env["XAUTHORITY"] = os.environ.get("XAUTHORITY", os.path.expanduser("~/.Xauthority"))
            proc = subprocess.Popen(cmd, env=env)
            launched.append({'artist_num': m['artist_num'], 'process': proc, 'pid': proc.pid})
            print(f"Launched app for Artist {m['artist_num']} (PID: {proc.pid})")
        except Exception as e:
            print(f"Failed to launch for Artist {m['artist_num']}: {e}")

    # Wait for Rust apps to initialize and take over the screen, then close UI
    time.sleep(1.5)
    close_tap_ui()

    print("\nWaiting for all applications to close...")
    for app in launched:
        try:
            code = app['process'].wait()
            print(f"Artist {app['artist_num']} app exited (code {code})")
        except Exception as e:
            print(f"Error waiting for Artist {app['artist_num']} app: {e}")

    print("All done.")

if __name__ == "__main__":
    main()
