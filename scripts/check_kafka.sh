#!/usr/bin/env bash
set -euo pipefail
root=/tmp/hotel-revenue-runtime
cd "$(dirname "$0")/.."
runtime="$PWD/data/local/kafka_2.13-3.9.0"
export JAVA_HOME="$root/jre/usr/lib/jvm/java-17-openjdk-amd64"
export PATH="$JAVA_HOME/bin:$root/py/bin:$PATH"
export KAFKA_HEAP_OPTS="-Xms256m -Xmx384m"
state=$(mktemp -d "$root/kafka.XXXXXX")
cat > "$state/server.properties" <<CONFIG
node.id=1
process.roles=broker,controller
listeners=PLAINTEXT://127.0.0.1:19092,CONTROLLER://127.0.0.1:19093
advertised.listeners=PLAINTEXT://127.0.0.1:19092
controller.listener.names=CONTROLLER
controller.quorum.voters=1@127.0.0.1:19093
listener.security.protocol.map=CONTROLLER:PLAINTEXT,PLAINTEXT:PLAINTEXT
inter.broker.listener.name=PLAINTEXT
offsets.topic.replication.factor=1
transaction.state.log.replication.factor=1
transaction.state.log.min.isr=1
group.initial.rebalance.delay.ms=0
log.dirs=$state/data
CONFIG
id=$("$runtime/bin/kafka-storage.sh" random-uuid)
"$runtime/bin/kafka-storage.sh" format -t "$id" -c "$state/server.properties"
"$runtime/bin/kafka-server-start.sh" "$state/server.properties" > "$state/broker.log" 2>&1 &
broker=$!
trap 'kill "$broker" 2>/dev/null || true' EXIT
for attempt in {1..25}; do
  if "$runtime/bin/kafka-topics.sh" --bootstrap-server 127.0.0.1:19092 --list >/dev/null 2>&1; then break; fi
  kill -0 "$broker" || { tail -20 "$state/broker.log"; exit 1; }
  sleep 2
done
python -m hotel_studio.kafka_adapter produce --bootstrap 127.0.0.1:19092 --topic booking-events --limit 10
python -m hotel_studio.kafka_adapter consume --bootstrap 127.0.0.1:19092 --topic booking-events --checkpoint "$state/replay.sqlite" --limit 20
python -m hotel_studio.kafka_adapter consume --bootstrap 127.0.0.1:19092 --topic booking-events --checkpoint "$state/replay.sqlite" --group replay-verification --limit 20
python -c "import sqlite3; c=sqlite3.connect('$state/replay.sqlite'); assert c.execute('select count(*) from bookings').fetchone()==(10,); assert c.execute('select count(*) from seen').fetchone()==(20,); print('reconciled 10 bookings, 20 unique lifecycle events')"
