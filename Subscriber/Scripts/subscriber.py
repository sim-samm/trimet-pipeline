from concurrent.futures import TimeoutError
from google.cloud import pubsub_v1
from datetime import datetime
import os
import json
import signal
import atexit
import threading
import time
import logging
from typing import Dict, List, Any, Optional, Callable

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("bus_subscriber")

class BusDataSubscriber:
    """
    A class to subscribe to and process bus data from Google Pub/Sub.
    Implements OOP principles with proper encapsulation and separation of concerns.
    """
    # Default configuration
    DEFAULT_PROJECT_ID = "cs510-trimet-query-crew"
    DEFAULT_SUBSCRIPTION_ID = "bus-data-sub"
    
    def __init__(self, project_id=None, subscription_id=None, output_dir=None):
        """Initialize the BusDataSubscriber with configuration settings."""
        self.project_id = project_id or self.DEFAULT_PROJECT_ID
        self.subscription_id = subscription_id or self.DEFAULT_SUBSCRIPTION_ID
        self.output_dir = output_dir or os.getcwd()
          # Generate output files with timestamp for uniqueness
        timestamp = datetime.today().strftime('%Y%m%d_%H%M%S')
        self.main_output_file = os.path.join(self.output_dir, f"bus_data_{timestamp}.json")
        self.stop_event_output_file = os.path.join(self.output_dir, f"stop_event_data_{timestamp}.json")
        self.unknown_stop_event_output_file = os.path.join(self.output_dir, f"unknown_stop_event_data_{timestamp}.json")
        
        # Initialize statistics trackers
        self.record_count = 0
        self.stop_event_record_count = 0
        self.unknown_stop_event_record_count = 0
        self.vehicle_counts = {}
        
        # Initialize file structure
        self._initialize_output_files()
        
        # Set up Pub/Sub client
        self.subscriber = pubsub_v1.SubscriberClient()
        self.subscription_path = self.subscriber.subscription_path(
            self.project_id, self.subscription_id
        )
        
        # Create event for coordinating shutdown
        self.shutdown_event = threading.Event()
        
        # Register shutdown handlers
        signal.signal(signal.SIGTERM, self._handle_shutdown)
        signal.signal(signal.SIGINT, self._handle_shutdown)
        atexit.register(self._finalize_json_files)
        
        # Store the future for the streaming pull
        self.streaming_pull_future = None
    def _initialize_output_files(self):
        """Initialize the JSON files with opening brackets."""
        for filepath in [self.main_output_file, self.stop_event_output_file, self.unknown_stop_event_output_file]:
            with open(filepath, 'w') as f:
                f.write('[\n')
            logger.info(f"Initialized output file: {filepath}")
    
    def _finalize_json_files(self):
        """Close the JSON files with proper formatting."""
        for filepath in [self.main_output_file, self.stop_event_output_file, self.unknown_stop_event_output_file]:
            if os.path.exists(filepath) and os.path.getsize(filepath) > 1:  # More than just '[\n'
                with open(filepath, 'a') as f:
                    f.write('\n]')
                logger.info(f"Finalized output file: {filepath}")
    
    def _handle_shutdown(self, signum, frame):
        """Handle shutdown signal by canceling the subscription and finalizing files."""
        logger.info("Shutdown signal received! Beginning graceful shutdown...")
        self._print_statistics()
        self.shutdown_event.set()
        
        if self.streaming_pull_future:
            self.streaming_pull_future.cancel()
    
    def _append_to_file(self, filepath: str, data: Dict[str, Any], is_first: bool) -> None:
        """Append JSON data to a file, handling proper JSON array formatting."""
        with open(filepath, 'a') as f:
            if not is_first:
                f.write(',\n')
            f.write(json.dumps(data))
    
    def _is_first_record(self, filepath: str) -> bool:
        """Check if this is the first record in the file."""
        with open(filepath, 'r') as f:
            content = f.read().strip()
            # If file just contains the opening bracket, this is the first record
            return content == '['
    
    def _update_statistics(self, data: Dict[str, Any]) -> None:
        """Update statistics based on the processed record."""
        vehicle_id = data.get('vehicle_id')
        if vehicle_id:
            self.vehicle_counts[vehicle_id] = self.vehicle_counts.get(vehicle_id, 0) + 1
    def _print_statistics(self) -> None:
        """Print current processing statistics."""
        logger.info(f"Total records processed: {self.record_count}")
        logger.info(f"Records with valid stop event IDs: {self.stop_event_record_count}")
        logger.info(f"Records with unknown stop event IDs: {self.unknown_stop_event_record_count}")
        
        # Show top vehicles by record count
        if self.vehicle_counts:
            top_vehicles = sorted(self.vehicle_counts.items(), key=lambda x: x[1], reverse=True)[:5]
            logger.info("Top 5 vehicles by record count:")
            for vehicle_id, count in top_vehicles:
                logger.info(f"  Vehicle {vehicle_id}: {count} records")
    
    def callback(self, message: pubsub_v1.subscriber.message.Message) -> None:
        """Process incoming messages from Pub/Sub."""
        try:
            # Parse the message data
            data = json.loads(message.data.decode('utf-8'))
            
            # Determine record type based on trip_id format
            trip_id = data.get('trip_id', '')
            is_unknown_trip = trip_id and trip_id.startswith('unknown_')
            
            # Update record counts
            self.record_count += 1
            if is_unknown_trip:
                self.unknown_trip_record_count += 1
            else:
                self.trip_record_count += 1
            
            # Update statistics
            self._update_statistics(data)
            
            # Append to main output file
            is_first_main = self._is_first_record(self.main_output_file)
            self._append_to_file(self.main_output_file, data, is_first_main)
            
            # Append to the appropriate specialized file
            if is_unknown_trip:
                is_first = self._is_first_record(self.unknown_trip_output_file)
                self._append_to_file(self.unknown_trip_output_file, data, is_first)
            else:
                is_first = self._is_first_record(self.trip_output_file)
                self._append_to_file(self.trip_output_file, data, is_first)
            
            # Log progress periodically
            if self.record_count % 50000 == 0:
                logger.info(f"Processed {self.record_count} messages so far...")
                self._print_statistics()
            
            # Acknowledge the message
            message.ack()
            
        except Exception as e:
            logger.error(f"Error processing message: {e}")
            message.nack()
    
    def start(self) -> None:
        """Start the subscription process."""
        logger.info(f"Starting BusDataSubscriber...")
        logger.info(f"Listening for messages on {self.subscription_path}")
        logger.info(f"Output files will be saved to: {self.output_dir}")
        
        with self.subscriber:
            while not self.shutdown_event.is_set():
                try:
                    # Start the subscriber
                    self.streaming_pull_future = self.subscriber.subscribe(
                        self.subscription_path,
                        callback=self.callback
                    )
                    
                    # Wait for messages to arrive
                    self.streaming_pull_future.result()
                    
                except Exception as e:
                    logger.error(f"Error in subscription: {e}")
                    if self.shutdown_event.is_set():
                        break
                    
                    # Avoid tight loop on errors
                    time.sleep(5)
        
        # Print final statistics
        logger.info("\nSubscription ended.")
        self._print_statistics()

# Create module-level subscriber instance for backward compatibility
subscriber_instance = None

def main():
    """Main entry point for the subscriber."""
    # Create and start the subscriber
    subscriber = BusDataSubscriber()
    subscriber.start()

if __name__ == "__main__":
    main()
