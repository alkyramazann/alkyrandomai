"""Download a real public dataset (needs Kaggle API credentials). Verify the dataset licence on its page first."""
import subprocess, sys, zipfile, glob
SLUG = "arshkon/linkedin-job-postings"
try:
    subprocess.run(["kaggle", "datasets", "download", "-d", SLUG, "-p", "data/raw"], check=True)
    zipfile.ZipFile(glob.glob("data/raw/*.zip")[0]).extractall("data/raw")
    print("Now copy data/raw/job_postings.csv to data/jobs.csv and start the app.")
except Exception as e:
    sys.exit(f"Download failed ({e}). Get it manually from https://www.kaggle.com/datasets/{SLUG}, save as data/jobs.csv, or use the Upload Studio.")
