cd ~   # or wherever the zip downloaded to
unzip -o sojip.zip -d ~/

cd ~/sojip
make version          # prints the fingerprint; should read 6f50b82ae378bf79
make verify-build     # lists any file that isn't exactly this build (stale, or edited by you)
make dev              # creates .env if missing; leave it running


# second terminal:
make migrate          # no new migrations this time; harmless
make seed-all         # only for an empty database; safe to re-run
make check-links

# Is the code in the image, or only the running process that's stale?
docker compose -f docker-compose.dev.yml exec backend grep -c concepts app/api/v1/router.py
#   0 → old image: re-extract the newest zip, then run the rebuild below
#   2 → image is fine, process is stale: just restart

docker compose -f docker-compose.dev.yml build backend worker frontend
docker compose -f docker-compose.dev.yml up -d --force-recreate backend worker frontend
# or, if the image already had it:
docker compose -f docker-compose.dev.yml restart backend worker




cd ~
NEW=$(for z in ~/sojip*.zip ~/Downloads/sojip*.zip; do [ -f "$z" ] && unzip -p "$z" sojip/BUILD.txt 2>/dev/null | grep -q 6f50b82ae378bf79 && echo "$z"; done | head -1)
if [ -z "$NEW" ]; then
  echo "The new build was not found in ~ or ~/Downloads. Download sojip.zip from the chat again, then run this block again."
else
  echo "extracting: $NEW"
  unzip -o "$NEW" -d ~/ >/dev/null && cd ~/sojip && make version
  docker compose -f docker-compose.dev.yml restart backend worker
  echo "waiting for the backend..."
  for i in $(seq 1 30); do
    [ "$(curl -s -o /dev/null -w '%{http_code}' http://localhost:8020/api/v1/health)" = "200" ] && break
    sleep 2
  done
  curl -s -o /dev/null -w "concepts route (401 = present, 404 = missing): %{http_code}\n" http://localhost:8020/api/v1/concepts
  make check-links
fi