import sqlite3
import csv
import requests
import threading

CSV_FILE_NAME = "students-details.csv"
DB_NAME = "class.db"
PBLMS_ATTR = "data-e2e-loaded"

# Depends on your csv file header
ROLLNO = 0
NAME = 1
LEETCODE_ID = 8

# Depends on your schema
LEETCODE_ID_SCHEMA = 2
NAME_SCHEMA = 1
ROLLNO_SCHEMA = 0

def init_db(conn, cursor):
  # Here fouls column indicate how many times the student hasn't finished the threshold amt of problems within the given time.
  cursor.execute("""
    CREATE TABLE Student (
      rollno VARCHAR(6) PRIMARY KEY,
      name VARCHAR(40),
      leetcode_id VARCHAR(40) UNIQUE NOT NULL,
      pblms NUMERIC(4) DEFAULT 0,
      lastUpdated TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
      fouls NUMERIC(3) DEFAULT 0
    )
  """)
  conn.commit()
  
  with open("./{}".format(CSV_FILE_NAME), "r") as csvFile:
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
      print(res.json()["data"]["matchedUser"]["submitStats"]["acSubmissionNum"][0]["count"], stud[ROLLNO_SCHEMA])
    else:
      print(stud[NAME_SCHEMA], " has wrong leetcode username!")

def update_pblms_count(conn, cursor):
  cursor.execute("""
    SELECT * FROM Student
""")
  res = cursor.fetchall()

  for stud in res:
    thread = threading.Thread(target=fetch_worker, args=(stud,))
    thread.start()
   
def main():
  with sqlite3.connect("./{}".format(DB_NAME)) as conn:
    cursor = conn.cursor()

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
