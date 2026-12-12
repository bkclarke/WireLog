# WireLog

WireLog keeps the records for a research vessel's winch wires: casts,
cruises, wires and their safe working tensions, break tests, lubrication,
cutbacks and reterminations, and tension calibrations. A UDP logger records
each winch's payout, speed and tension, which WireLog uses to chart casts
and to calculate maximum tension and payout when a cast ends.

## How it runs

`compose.yaml` runs three containers:

| Service  | What it does | Data |
|----------|--------------|------|
| `web`    | The Django web app (gunicorn), on port **8001** | SQLite database and uploads in `persistent/` |
| `mysql`  | MySQL 8.4 for winch telemetry | Docker volume `wirelog_mysql_data` |
| `logger` | Listens for winch UDP messages, writes them to MySQL and, if set up, sends them to Grafana Live | Status heartbeat in `persistent/` |

A fourth process, `service_status_reporter.py`, runs on the host (not in
Docker). It checks the three containers and feeds the Service Status page
and the warning banner.

## Deploying on Linux (Ubuntu)

The steps below are for a Linux server on the ship's network. The logger
uses host networking to receive UDP broadcasts, which only works on Linux.
To try WireLog on a Mac or Windows PC, see
[Evaluating on macOS or Windows](#evaluating-on-macos-or-windows).

### 1. Install the prerequisites

- Docker Engine and the Docker Compose plugin
  ([instructions](https://docs.docker.com/engine/install/ubuntu/))
- Git and Python 3 (Python is only needed for the status reporter)

Let your user run Docker without `sudo`, then log out and back in:

```sh
sudo usermod -aG docker $USER
```

### 2. Get the code

Clone into a path without spaces:

```sh
git clone https://github.com/bkclarke/WireLog.git
cd WireLog
```

### 3. Create the configuration

```sh
./setup.sh
```

Enter the server's LAN IPv4 address when asked. The script writes `.env`
with a new Django secret key and MySQL passwords, and allows the site to be
opened at `http://<that address>:8001`. It does nothing if `.env` already
exists. To allow other addresses later, edit `DJANGO_ALLOWED_HOSTS` and
`DJANGO_CSRF_TRUSTED_ORIGINS` in `.env` and restart (`docker compose up -d`).

### 4. Start WireLog

```sh
docker compose up -d --build
```

The first start builds the image and initialises MySQL, which takes a few
minutes. The web container applies database migrations every time it
starts. Check that all three containers are running:

```sh
docker compose ps
```

### 5. Create the first administrator

```sh
./create_admin.sh
```

There is no public sign-up page: administrators create the other accounts
in the Django admin at `http://<server>:8001/admin/` (Users → Add user).
Only administrators (superusers) can see the Service Status page or delete
records from the inventory, maintenance and report pages.

### 6. Install the status reporter

```sh
sudo ./install_status_reporter.sh
```

This installs and starts the `wirelog-status-reporter` systemd service,
running as your user. Without it, every page shows a "Data logging error"
banner. To remove it, run `sudo ./install_status_reporter.sh uninstall`.

### 7. Open the firewall

If the server runs a firewall, allow the web port and each UDP port the
winches send to, for example with `ufw`:

```sh
sudo ufw allow 8001/tcp
sudo ufw allow 5000/udp    # one rule per winch UDP port
```

### 8. Configure the winches

Open `http://<server>:8001/`, log in, and:

1. Under **Setup → Vessel**, enter the vessel name and operating
   institution. They appear on reports such as the UNOLS tension member
   report.
2. Add each winch under **Equipment → Winches**.
3. Open each winch's page (click its name) and, under **UDP streams**,
   add a stream: the listen address (`0.0.0.0` for all interfaces) and
   the port it sends to. The logger picks up changes within a few
   seconds; no restart is needed. The same page holds the winch's
   **Logging settings**. Only administrators can change either.
4. Check the **Logging status** and **Service status** tabs under **System**.

Each winch must send one UDP message per reading, in this format:

```
<controller ID>,<YYYY-MM-DD HH:MM:SS>,<payout>,<speed>,<tension>
```

for example `1,2026-12-11 14:00:00,150,20,1800`. The first field is the
ID of the winch's LCI-90 controller, which is how the logger tells which
controller sent the message. It must match the **Controller ID** of the
winch the stream belongs to, shown on the winch's page and set with
**Edit details**. To send a test reading from the
server itself:

```sh
echo "1,$(date -u '+%Y-%m-%d %H:%M:%S'),150,20,1800" | nc -u -w1 127.0.0.1 5000
```

### 9. Send readings to Grafana Live (optional)

The logger can also send every reading it parses to a Grafana server's
Live push endpoint, for real-time Grafana dashboards. It works like the
OpenRVDAS `GrafanaLiveWriter`.

1. In Grafana, create a service account with the **Editor** role (a
   Viewer token is refused) and add a token to it.
2. Save the token in `persistent/grafana_token` and run
   `chmod 600 persistent/grafana_token`.
3. In `.env`, set:

   ```
   GRAFANA_LIVE_URL=http://<grafana server>:3000
   GRAFANA_LIVE_STREAM=wirelog
   GRAFANA_TOKEN_FILE=/app/persistent/grafana_token
   ```

   The path is inside the container, where the project folder is `/app`.
   `GRAFANA_API_TOKEN=<token>` works instead of a token file, but leaves
   the token in `.env`.
4. Run `docker compose up -d logger`. Its log says
   `Sending readings to Grafana Live at …`.

Each winch appears in Grafana as the Live channel
`stream/<GRAFANA_LIVE_STREAM>/<winch name>`, with `payout`, `speed` and
`tension` fields and a `winch_id` label. Spaces and other characters
Grafana doesn't allow in channel names become `_`, so the CTD Winch is
`stream/wirelog/CTD_Winch`. Renaming a winch changes its channel.

Grafana gets idle readings too, before the logger's idle filter and
binning decide what goes into MySQL. Readings are timestamped when the
logger receives them, not with the winch display's clock. They are sent
about once a second; if Grafana can't be reached they are dropped, not
retried, and the logger keeps running. `persistent/logging_status.json`
shows what was sent and the last error under `grafana_live`.

## Day-to-day operation

| Task | Command (from the WireLog folder) |
|------|-----------------------------------|
| See container status | `docker compose ps` |
| Follow the logger's output | `docker compose logs -f logger` |
| Follow the web app's output | `docker compose logs -f web` |
| Restart everything | `docker compose restart` |
| Stop / start | `docker compose stop` / `docker compose start` |
| Status reporter | `systemctl status wirelog-status-reporter` |
| Reset an admin password | `docker compose exec web python manage.py changepassword <username>` |

The containers restart automatically after a reboot, as long as Docker
starts at boot (the default on Ubuntu).

### Updating

```sh
git pull
docker compose up -d --build
```

Migrations run when the web container starts. If `service_status_reporter.py`
changed, also run `sudo systemctl restart wirelog-status-reporter`.

### Backups

Everything WireLog stores is in two places. Back up both:

- **Records** (casts, wires, cruises and the rest) and uploaded files:
  the `persistent/` folder. Stop the web container first so the SQLite
  database is not mid-write:

  ```sh
  docker compose stop web
  tar czf wirelog-persistent-$(date +%F).tar.gz persistent/
  docker compose start web
  ```

- **Winch telemetry** in MySQL:

  ```sh
  docker compose exec -T mysql sh -c 'exec mysqldump -uroot -p"$MYSQL_ROOT_PASSWORD" winch_data' > winch_data-$(date +%F).sql
  ```

Also keep a copy of `.env`: the MySQL passwords in it must match the
existing database.

### Removing WireLog

`docker compose down` stops and removes the containers but keeps all data.
`docker compose down -v` also **deletes the MySQL telemetry volume**.

## Evaluating on macOS or Windows

The logger's host networking is meant for a Linux server. On Docker
Desktop, add a `compose.override.yaml` next to `compose.yaml` that puts the
logger on the Compose network instead, and publishes the UDP ports you will
use:

```yaml
services:
  logger:
    network_mode: !reset null
    environment:
      MYSQL_HOST: mysql
      MYSQL_PORT: "3306"
    ports:
      - "127.0.0.1:5000-5010:5000-5010/udp"
    depends_on: [mysql]
```

Then follow steps 3–5 and 8 above, entering `127.0.0.1` as the address in
`setup.sh` and opening <http://localhost:8001/>. Docker Compose reads
`compose.override.yaml` automatically. The status reporter needs systemd,
so on a Mac run it in a terminal instead (`python3 service_status_reporter.py`);
on Windows the warning banner stays on.

This setup only receives UDP sent to the machine itself, so it suits trying
WireLog out rather than logging a real winch.

## Not covered

`compose.prod.yaml` is not used by these instructions. It has no MySQL
service and only listens on `127.0.0.1`, so it needs an external MySQL
server and a reverse proxy such as nginx in front of it.
