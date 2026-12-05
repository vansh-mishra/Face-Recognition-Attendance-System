# SmartVision Team | B.Tech CSE AIML
Extract this entire folder, then double-click START.bat on the presentation laptop. The first run installs Flask and OpenCV into the project's virtual environment. Keep the terminal open and use the browser tab it opens. The launcher picks a free port.

[PROJECT LIVE LINK](https://jerusalem-exceptions-brings-correlation.trycloudflare.com/)

## First launch
Choose First visit? Set up staff accounts. Set the admin password, teacher password and common initial password for the three demo student logins. The staff usernames are admin and teacher.

 Name | Course |
 --- | --- |
 Vansh Mishra | B.Tech CSE AIML |
 Sandeep Sharma | B.Tech CSE AIML |
 Mridul Agarwal | B.Tech CSE AIML |

Setup creates these three profiles once, in section 2A, with zero photographs, sessions or attendance marks. The local team_data folder keeps new registrations and check-ins between launches. This package is a fresh project in its own folder.

## Enroll the faces
Sign in as admin. Use Enroll Face Photo on the right and select the person being photographed. Confirm their consent. Click Start face capture once. The webcam collects ten quality-checked samples, saves the batch for the selected student, and stops automatically. Turn slightly between frames. To replace a student’s saved photos, start capture again. Confirm the message “The previous photos will be deleted if you capture more new photos.” Agree deletes their old photos and saves the new set automatically when ten valid samples are collected. Repeat for each student. Register Student on the left is for additional people.

## Take attendance
Sign in as teacher. Select a section and a class period, then click Start live attendance and grant camera permission. Each student faces the camera alone. The register on the right updates after three consecutive accepted matches. A repeated check-in preserves the first time. Unknown faces cannot write a mark. Students are pending until recognized or the teacher finishes attendance. Stop camera pauses scanning. Finish attendance marks the remaining names absent. Restarting that day's course session resumes the same roster and preserves existing check-ins.

The student portal shows each person's recorded history. Pending sessions are excluded from the attendance percentage until the student is recognized or the session is finished. The class list is fixed at first opening each day, so register additional students before the class starts.

## Technology
Python, Flask, OpenCV Haar Cascade and LBPH, SQLite, HTML, CSS, JavaScript and Chart.js. Recognition is sensitive to lighting and camera quality. Rehearse with your actual three volunteers before presenting. It has no liveness detection.


## Rehearse and measure recognition
In the teacher portal, open Rehearse recognition without recording attendance. Enroll all three students first. Give each ten fresh attempts and include ten attempts by an unregistered volunteer (40 trials). Step out of view between attempts. Vary lighting, glasses and slight head angle. Count one result per attempt, using the same time limit, e.g. five seconds. Count a missing result for a known student as a miss. For an unknown volunteer, count an explicit unknown result as correct and score a detection timeout separately as inconclusive. Report correct outcomes divided by all trials, and separately report unknown volunteers incorrectly assigned a name. Keep errors and timeouts in the denominator. This measures your rehearsal conditions; do not claim general classroom accuracy. The three-match attendance rule can be tested separately in a live session.

## Administrator section and student search
All students use the B.Tech CSE AIML course. Sections are 2A, 2B, 2C, 2D, 2E and 2F. Choose a section to see only that section's students and its current student count in Enroll Face Photo. Search by student ID to select an existing profile; its section is filled automatically. New students can be registered into any of these sections.

When a student already has face samples, starting another capture asks for agreement to delete the previous photos. Agreeing clears the old samples and captures a fresh set of ten. When all ten usable samples are collected, they are saved automatically and the recognizer retrains the next time it scans.

Teachers select both the section and one of eight periods. Each section-period has a separate daily attendance register.
