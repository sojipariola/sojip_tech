# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Raspberry Pi &amp; Real Deployment",
    "From flashing an SD card to a service that survives reboots, crashes, and flaky Wi-Fi",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Get a headless Pi on the network and run one script.")
d.h1("Flashing Raspberry Pi OS")
d.p("Raspberry Pi Imager (from the Raspberry Pi Foundation) writes the OS to an SD card and lets "
    "you pre-configure Wi-Fi, hostname, and SSH before first boot &mdash; so a &ldquo;headless&rdquo; "
    "Pi (no monitor, no keyboard) can be reached over the network the moment it powers on.")
d.bullets([
    "Choose <b>Raspberry Pi OS Lite</b> for a server/sensor project with no desktop &mdash; it "
    "boots faster and uses far less of the SD card and RAM.",
    "In Imager's advanced options (the gear icon), set the hostname, <b>create your own "
    "username and password</b>, enable SSH, and enter your Wi-Fi credentials before writing "
    "the card.",
])
d.h1("Your First SSH Session")
d.code(
    "ssh yourname@raspberrypi.local\n"
    "sudo apt update && sudo apt full-upgrade -y\n"
    "sudo raspi-config    # timezone, hostname, and other one-time settings"
)
d.callout("<b>About the username.</b> Current Raspberry Pi OS no longer ships a default "
          "<font face='Courier'>pi</font> user &mdash; you choose the username in Imager. The rest "
          "of this guide writes <font face='Courier'>pi</font> in paths like "
          "<font face='Courier'>/home/pi/sensor</font> and in "
          "<font face='Courier'>User=pi</font> lines; substitute the username you created.")
d.h1("Running a Python Script on the Pi")
d.code(
    "python3 -m venv .venv\n"
    "source .venv/bin/activate\n"
    "pip install requests\n"
    "python3 sensor_read.py"
)
d.p("The Pi runs standard Linux &mdash; almost everything you already know about Python, pip, "
    "and virtual environments applies unchanged. The differences show up around GPIO pins and "
    "resource limits, not the language itself.")

d.h1("Reading a GPIO Pin")
d.code(
    "from gpiozero import Button\n"
    "from signal import pause\n\n"
    "button = Button(2)   # GPIO pin 2\n"
    "button.when_pressed = lambda: print(\"Pressed!\")\n"
    "pause()",
)
d.exercise(
    "A script that survives a disconnect",
    "SSH into a Pi (or a Linux VM if you don't have hardware yet), write a small Python script "
    "that logs the current time to a file every 5 seconds, start it with "
    "<font face='Courier'>nohup python3 logger.py &amp;</font>, disconnect your SSH session, and "
    "reconnect later to confirm it's still running and still logging.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "A service that survives reboots — not just disconnects.")
d.h1("Why nohup Isn't Enough")
d.p("A script started with <font face='Courier'>nohup ... &amp;</font> survives your SSH session "
    "ending, but not a reboot, a crash, or a power blip &mdash; exactly the conditions a device "
    "sitting on a shelf somewhere will eventually hit. That's what systemd is for.")
d.h1("A Real systemd Service on the Pi")
d.code(
    "# /etc/systemd/system/sensor-logger.service\n"
    "[Unit]\n"
    "Description=Sensor Logger\n"
    "After=network-online.target\n"
    "Wants=network-online.target\n\n"
    "[Service]\n"
    "ExecStart=/home/pi/sensor/.venv/bin/python3 /home/pi/sensor/logger.py\n"
    "WorkingDirectory=/home/pi/sensor\n"
    "Restart=always\n"
    "RestartSec=5\n"
    "User=pi\n\n"
    "[Install]\n"
    "WantedBy=multi-user.target",
)
d.code(
    "sudo systemctl daemon-reload\n"
    "sudo systemctl enable --now sensor-logger\n"
    "sudo systemctl status sensor-logger\n"
    "journalctl -u sensor-logger --since \"10 minutes ago\""
)
d.p("<font face='Courier'>After=network-online.target</font> plus "
    "<font face='Courier'>Wants=network-online.target</font> tells systemd to wait for a real "
    "network connection, not just the network service existing &mdash; important on Wi-Fi, which "
    "can take a few seconds longer to associate than a wired connection.")

d.h1("Reading Sensors Reliably")
d.code(
    "import time\n"
    "from gpiozero import CPUTemperature\n\n"
    "cpu = CPUTemperature()\n\n"
    "while True:\n"
    "    try:\n"
    "        print(f\"CPU: {cpu.temperature:.1f}°C\")\n"
    "    except Exception as e:\n"
    "        print(f\"Read failed: {e}\")\n"
    "    time.sleep(5)"
)
d.callout("<b>Wrap every sensor read in a try/except.</b> A loose wire or a momentary I2C glitch "
          "is normal on real hardware &mdash; an unhandled exception here kills the whole process "
          "(systemd will restart it, but you'll lose readings and spam your logs with restart "
          "cycles in the meantime).")

d.exercise(
    "Turn your logger into a real service",
    "Write a systemd unit for your Basics logging script with "
    "<font face='Courier'>Restart=always</font>, install and enable it, then actually test "
    "resilience: <font face='Courier'>sudo systemctl restart sensor-logger</font> while tailing "
    "its journal, and pull the Pi's power (or reboot it) to confirm it comes back on its own.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Remote deployment, OTA updates, and watchdogs.")
d.h1("Deploying Code to a Fleet, Not One Board")
d.p("Manually SCP-ing files to one Pi doesn't scale past a single device. Two common patterns:")
d.h2("Git-based deploy")
d.code(
    "# on the Pi, one-time setup: a bare repo to push to, and a folder to deploy into\n"
    "git init --bare /home/pi/sensor.git\n"
    "mkdir -p /home/pi/sensor",
)
d.code(
    "#!/bin/bash\n"
    "# check out the pushed branch into the live folder, then restart the service\n"
    "git --work-tree=/home/pi/sensor --git-dir=/home/pi/sensor.git checkout -f main\n"
    "sudo systemctl restart sensor-logger",
    "/home/pi/sensor.git/hooks/post-receive   (then: chmod +x on this file)",
)
d.code(
    "# from your dev machine, once\n"
    "git remote add pi yourname@raspberrypi.local:/home/pi/sensor.git\n\n"
    "# every deploy after that\n"
    "git push pi main",
)
d.callout("<b>Two things that make a deploy look successful while doing nothing.</b> The hook "
          "must be executable (<font face='Courier'>chmod +x</font>) or Git silently skips it. And "
          "it runs without a terminal, so <font face='Courier'>sudo systemctl restart</font> cannot "
          "ask for a password: allow exactly that one command, with "
          "<font face='Courier'>sudo visudo -f /etc/sudoers.d/sensor-deploy</font> containing "
          "<font face='Courier'>yourname ALL=(root) NOPASSWD: /usr/bin/systemctl restart "
          "sensor-logger</font>.")
d.h2("Docker on ARM")
d.code(
    "# python:3.11-slim is multi-arch: a Pi pulls the arm64 variant automatically\n"
    "FROM python:3.11-slim\n"
    "WORKDIR /app\n"
    "COPY requirements.txt .\n"
    "RUN pip install --no-cache-dir -r requirements.txt\n"
    "COPY . .\n"
    "CMD [\"python3\", \"logger.py\"]",
)
d.p("Note the comment sits on its own line: a Dockerfile does not allow a trailing "
    "<font face='Courier'>#</font> comment after an instruction, and "
    "<font face='Courier'>FROM python:3.11-slim  # ...</font> fails to build. "
    "Most official images publish multi-architecture manifests, so the same "
    "<font face='Courier'>docker run</font> command that works on your laptop pulls an "
    "arm64-compatible image automatically on a Pi &mdash; no separate Dockerfile needed for most "
    "cases.")

d.h1("Watchdogs: When Even systemd Isn't Enough")
d.p("<font face='Courier'>Restart=always</font> handles a crashed process. A hardware watchdog "
    "handles the case where the whole board has hung and nothing, including systemd, is "
    "responding at all.")
d.code(
    "# /boot/firmware/config.txt\n"
    "dtparam=watchdog=on"
)
d.code(
    "# /etc/systemd/system.conf\n"
    "RuntimeWatchdogSec=15",
    "systemd feeds the hardware watchdog itself; if it stops (system hung), the board reboots",
)

d.h1("Health Reporting from a Headless Device")
d.p("A Pi on a shelf with no screen needs to tell you it's alive from a distance &mdash; the same "
    "health-check discipline as any deployed service, just with a device instead of a container.")
d.code(
    "import requests\nimport time\n\n"
    "def send_heartbeat():\n"
    "    try:\n"
    "        requests.post(\"https://your-api.example.com/heartbeat\",\n"
    "                       json={\"device_id\": \"pi-01\", \"status\": \"ok\"}, timeout=5)\n"
    "    except requests.RequestException:\n"
    "        pass  # network hiccup — next heartbeat in 60s will retry\n\n"
    "while True:\n"
    "    send_heartbeat()\n"
    "    time.sleep(60)"
)
d.callout("<b>A missing heartbeat is itself the signal.</b> Your server-side monitoring should "
          "alert when a device <i>hasn't</i> checked in within some window &mdash; not wait for "
          "the device to affirmatively report that it's broken, which it often can't do if it's "
          "the thing that's actually hung.")

d.exercise(
    "A deployable, watchdog-protected device",
    "Set up the git-based deploy pattern above (or Docker, if you have a Pi to test on) so a "
    "push updates and restarts your service automatically. Enable the hardware watchdog, and add "
    "a heartbeat loop posting to any endpoint you control (even a simple FastAPI route that just "
    "logs the timestamp) every 60 seconds.",
)

d.build(pdf_path("raspberry-pi-and-deployment"), "Raspberry Pi & Real Deployment")
print("Built PDF")
