import time

from plyer import notification

if __name__ == "__main__":
    while True:
        notification.notify(
            title="ALERT!!!",
            message="Take a break! It has been an hour",
            timeout=10,
            app_name="Python Notifier",
        )
        time.sleep(3600)
