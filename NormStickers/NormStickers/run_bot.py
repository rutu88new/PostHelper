
import os
import subprocess

# Set environment variables
os.environ["BOT_TOKEN"] = "8169476976:AAHcM7_U1Rqr30S59krOg-ShYZXiSLYL-3w"
os.environ["TARGET_CHANNEL_ID"] = "-1003033487284"

# Run the main script
if __name__ == "__main__":
    subprocess.run(["python", "main.py"])
