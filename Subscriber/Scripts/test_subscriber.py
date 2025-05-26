from concurrent.futures import TimeoutError
from google.cloud import pubsub_v1
from datetime import datetime
import os
import json
import signal
import atexit
import threading
import time

class BusDataRecever:
    pass

project_id = "test-project"
subscription_id = "test-sub"
topic_id = "test-topic"

subscriber = pubsub_v1.SubscriberClient()
subscription_path = subscriber.subscription_path(project_id, subscription_id)

# Build publisher topic
publisher = pubsub_v1.PublisherClient()
topic_path = publisher.topic_path(project_id, topic_id)

# Create Subscription
try:
    subscriber.create_subscription(name=subscription_path, topic=topic_path)
    print(f"✅ Created subscription: {subscription_path}")
except Exception:
    print(f"⚠️ Subscription already exists or error ignored")

output_file = f"bus_data_{datetime.today().strftime('%Y%m%d_%H%M%S')}.json"
shutdown_event = threading.Event()
record_count = 0

with open(output_file, 'w') as f:
    f.write('')

def callback(message: pubsub_v1.subscriber.message.Message) -> None:
    global record_count
    try:
        data = json.loads(message.data.decode('utf-8'))

        with open(output_file, 'a') as f:
            if os.path.getsize(output_file) == 0:
                f.write('[\n')  
            else:
                f.write(',\n')  
            f.write(json.dumps(data))

        record_count += 1

        if record_count % 50000 == 0:
            print(f"Processed {record_count} messages so far...")

        message.ack()  
    except Exception as e:
        print(f"Error processing message: {e}")
        message.nack()  

def finalize_json_file():
    if os.path.exists(output_file) and os.path.getsize(output_file) > 0:
        with open(output_file, 'a') as f:
            f.write('\n]')  

def handle_vm_shutdown(signum, frame):
    global vm_shutdown_flag
    print("Shutdown signal received! Beginning graceful shutdown...")
    print(f"{record_count} records written to {output_file}.")
    shutdown_event.set()
    streaming_pull_future.cancel()

signal.signal(signal.SIGTERM, handle_vm_shutdown)
atexit.register(finalize_json_file)

with subscriber:
    while True:
        try:
            streaming_pull_future = subscriber.subscribe(subscription_path, callback=callback)
            print(f"Listening for messages on {subscription_path}...\n")
            streaming_pull_future.result()
        except Exception as e:
            print(f"Error: subscriber stopped: {e}")
            if shutdown_event.is_set():
                break
            time.sleep(5) #avoid looping on errors

print(f"{record_count} records written to {output_file}.")
