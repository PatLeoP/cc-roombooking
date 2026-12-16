"""Azure Functions v2 entry points. All outputs are simulated receipts, not email."""

from functools import lru_cache
import logging
import os

import azure.functions as func

from booking_app.config import Settings
from booking_app.store import AzureTableStore
from booking_worker import AzureQueuePublisher, InvalidEvent, OutboxWorker


app = func.FunctionApp()


@lru_cache(maxsize=1)
def get_worker():
    settings = Settings.from_environment()
    if settings.storage_backend != "azure":
        raise ValueError("The hosted worker requires managed Azure Table storage.")
    store = AzureTableStore(settings.azure_table_endpoint, settings.azure_table_name,
                            settings.azure_connection_string or None)
    publisher = AzureQueuePublisher(os.environ["AZURE_QUEUE_ENDPOINT"], os.environ["BOOKING_QUEUE_NAME"])
    return OutboxWorker(store, publisher)


@app.function_name(name="DispatchBookingOutbox")
@app.schedule(schedule="0 * * * * *", arg_name="timer", run_on_startup=False, use_monitor=True)
def dispatch_booking_outbox(timer: func.TimerRequest):
    counts = get_worker().dispatch()
    logging.info("Outbox dispatch outcomes: %s", counts)


@app.function_name(name="ProcessBookingNotification")
@app.queue_trigger(arg_name="message", queue_name="%BOOKING_QUEUE_NAME%", connection="BookingQueue")
def process_booking_notification(message: func.QueueMessage):
    receipt = get_worker().process(message.get_body())
    logging.info("Notification event processed: event_id=%s status=%s channel=simulation",
                 receipt["event_id"], receipt["status"])


@app.function_name(name="RecordPoisonBookingNotification")
@app.queue_trigger(arg_name="message", queue_name="%BOOKING_POISON_QUEUE_NAME%", connection="BookingQueue")
def record_poison_booking_notification(message: func.QueueMessage):
    try:
        result = get_worker().poison(message.get_body())
    except InvalidEvent:
        # Invalid input cannot safely select a booking partition. Do not log its payload.
        logging.error("Malformed poison notification requires manual inspection; message_id=%s", message.id)
        raise
    logging.error("Notification needs operator recovery: event_id=%s status=%s",
                  result["event_id"], result["status"])
