import sqlite3
import csv
import requests
import threading
from datetime import date, timedelta

# General constants
CSV_DETAILS_FILE = "students-details.csv"
CSV_FOUL_FILE = "students-incomplete.csv"
DB_NAME = "class.db"

# Threshold values
THRESHOLD_DIFF = 5 # no. of leetcode problems to complete in THRESHOLD_DATE days
THRESHOLD_DAYS = 7 # in days

# Depends on your csv file header
ROLLNO = 0
NAME = 1
LEETCODE_ID = 8

# Depends on your schema
FOULS_SCHEMA = 4
LAST_UPDATED_SCHEMA = 3
PBLMS_COUNT_SCHEMA = 2
LEETCODE_ID_SCHEMA = 1
NAME_SCHEMA = 0
ROLLNO_SCHEMA = 5
NEW_SCHEMA = 6

foul_studs = []
foul_studs_lock = threading.Lock()

def init_db(conn, cursor):
  # Here fouls column indicate how many times the student hasn't finished the threshold amt of problems within the given time.
  cursor.execute("""
    CREATE TABLE Student (
      name VARCHAR(40),
      leetcode_id VARCHAR(40) UNIQUE NOT NULL,
      pblms NUMERIC(4) DEFAULT 0,
      lastUpdated DATE DEFAULT CURRENT_DATE,
      fouls NUMERIC(3) DEFAULT 0,
      rollno VARCHAR(6) PRIMARY KEY,
      new NUMERIC(1) DEFAULT 1
    )
  """)
  conn.commit()
  
  with open("./{}".format(CSV_DETAILS_FILE), "r") as csvFile:
    reader = csv.reader(csvFile)
    next(reader)

    for row in reader:
      cursor.execute("""
  INSERT INTO Student (rollno, name, leetcode_id) VALUES (?, ?, ?)
""", (row[ROLLNO], row[NAME], row[LEETCODE_ID]))

  conn.commit()
  csvFile.close()


def fetch_worker(stud):
  # Query extracted directly from the network tab in dev tools of the browser.
  res = requests.post("https://leetcode.com/graphql", headers={"User-Agent": "Mozilla/5.0"}, json={"query":"\n    query userSessionProgress($username: String!) {\n  allQuestionsCount {\n    difficulty\n    count\n  }\n  matchedUser(username: $username) {\n    submitStats {\n      acSubmissionNum {\n        difficulty\n        count\n        submissions\n      }\n      totalSubmissionNum {\n        difficulty\n        count\n        submissions\n      }\n    }\n  }\n}\n    ","variables":{"username":f"{stud[LEETCODE_ID_SCHEMA]}"},"operationName":"userSessionProgress"})

  if res.status_code == 200:
    data = res.json()

    if data.get("errors", None) is None:
      curr_count = res.json()["data"]["matchedUser"]["submitStats"]["acSubmissionNum"][0]["count"]
      diff = curr_count - stud[PBLMS_COUNT_SCHEMA]
      last_upd_date = date.fromisoformat(stud[LAST_UPDATED_SCHEMA])
      diff_days = (date.today() - last_upd_date).days
      foul = 0

      if (diff < (THRESHOLD_DIFF * (diff_days // THRESHOLD_DAYS))) and (diff_days >= THRESHOLD_DAYS):
        print(stud[NAME_SCHEMA], " has not completed the expected no. of problems!", sep="")
        foul = 1
        with foul_studs_lock:
          foul_studs.append(stud)

      if diff_days >= THRESHOLD_DAYS or stud[NEW_SCHEMA] == 0:
        stud[PBLMS_COUNT_SCHEMA] = curr_count
        stud[NEW_SCHEMA] = 0

      stud[LAST_UPDATED_SCHEMA] = (date.today() - timedelta(diff_days % THRESHOLD_DAYS)).isoformat()
      stud[FOULS_SCHEMA] += foul

    else:
      print(stud[NAME_SCHEMA], " has wrong leetcode username!", sep="")


def update_pblms_count(conn, cursor):
  cursor.execute("""
    SELECT * FROM Student
""")
  studs = cursor.fetchall()

  threads = []

  for stud in studs:
    thread = threading.Thread(target=fetch_worker, args=(stud,))
    threads.append(thread)
    thread.start()

  for thread in threads:
    thread.join()

  cursor.executemany("""
  UPDATE Student SET
    name = ?, leetcode_id = ?,
    pblms = ?, lastUpdated = ?, fouls = ?, new = ?
    WHERE rollno = ?
""", studs)

  with open("./{}".format(CSV_FOUL_FILE), "w") as csvFile:
    writer = csv.writer(csvFile)
    writer.writerow([
      "name", "leetcode_id", "pblms", "lastUpdated",
      "fouls", "rollno"
    ])
    writer.writerows(foul_studs)


def main():
  with sqlite3.connect("./{}".format(DB_NAME)) as conn:
    cursor = conn.cursor()
    cursor.row_factory = lambda _, row: list(row)

    res = cursor.execute("""
      SELECT name FROM sqlite_schema WHERE TYPE = "table"
  """)

    if res.fetchone() == None:
      init_db(conn, cursor)

    update_pblms_count(conn, cursor)

    cursor.close()
  conn.close()

if __name__ == "__main__":
  main()
