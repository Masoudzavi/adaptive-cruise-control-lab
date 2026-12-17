# Development notes

The original academic study and engineering direction are by Masoud Esmaeili. AI-assisted development tools were used during the software reconstruction, testing and documentation.

This file separates three things that are easy to blur.

## 1. Original academic work and engineering direction

The adaptive-cruise-control analysis is Masoud Esmaeili's own homework from the MSc in Mechatronics Engineering at the University of Rome Tor Vergata (course *Control of Mechanical Systems*, HW8): the model, the PID design by pole placement, the LQR and observer design, and the MATLAB implementation. The scope of this project, the decisions about what to keep, what to correct and what to question, and every approval along the way were his.

## 2. Software reconstruction and development methods

The modern software was built later, to make that study reproducible and teachable: the Python core, the tests, the static website, the lesson texts and the generated figures. A large share of this code and text was produced with an AI coding assistant working under the owner's direction, and then checked by tests and by review. It is therefore not accurate to describe the software as written by hand by one person, and this repository does not do so.

What keeps that honest:

- every number shown in the site and the README is generated from configuration files that name their source, and a test fails if a number is typed by hand;
- the original scripts are replayed as written, and the replay is compared with the saved MATLAB output at its printed precision;
- criticism of the original work is quoted from the report and attributed to the section it comes from, and the corrections are listed as errata with their evidence;
- every success claim has a negative test that can fail.

The git history contains commits whose messages carry an automatic co-author trailer from the development tool. They were left unchanged because rewriting history would break the provenance of the verified results; later commits carry no such trailer. GitHub may therefore list the tool as a contributor for the earlier commits.

## 3. Third-party components

Libraries, fonts and other components keep their own licences and are listed in `THIRD_PARTY.md`. The source code is under the MIT licence and the original educational text, diagrams and figures are under CC BY 4.0 (see `LICENSE` and `LICENSE-content`). The author's private source documents are not published, and short quotations from the author's own report appear in the errata only as evidence.
