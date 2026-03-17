# AI-DevOps-assistant

This project simulates a DevOps AI assistant that checks Crowd access, validates LDAP users, and suggests the appropriate team to request tool access.



Intructions:

Step 0: Prerequisites

•	Windows 10/11, 64-bit

•	Internet connection

•	Python 3.11.x (64-bit) recommended → Download Installer

•	PowerShell or Command Prompt





Step 1: Install Python

1\.	Run the downloaded .exe file.

2\.	Important: Check the box:

☑ Add Python to PATH

3\.	Click Install Now.

4\.	Verify installation:

python --version

pip --version

You should see Python 3.11.x and pip 26.x (or similar).



Step 2: Create Project Folder

Choose a folder for your demo:

mkdir C:\\Users\\username\\Demo\\ai-devops-assistant

cd C:\\Users\\username\\Demo\\ai-devops-assistant

Folder structure:

ai-devops-assistant/

│

├── app.py

├── ai\_engine.py

├── access\_checker.py

├── data/

│   ├── ldap\_users.json

│   ├── crowd\_groups.json

│   └── team\_contacts.json

└── requirements.txt





Step 3: Create Virtual Environment (Recommended)

python -m venv devops-ai

If you see script execution blocked, run first:

Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

Then activate:

.\\devops-ai\\Scripts\\activate

Prompt should now show (devops-ai).



Step 4: Install Required Packages

python -m pip install --upgrade pip

python -m pip install streamlit pandas langchain



Step 5: Add Mock Data

Create folder data and add files:

ldap\_users.json

crowd\_groups.json

team\_contacts.json



Step 6: Python Logic

access\_checker.py



requirements.txt

streamlit

pandas

langchain





Step 7: Run the Demo

streamlit run app.py

•	First-time onboarding: Leave email blank.

•	Browser opens at:

http://localhost:8501





Query	Output

Does John have Jenkins access?	John exists in LDAP but missing group 'jenkins-users'. Access needs to be granted.

Does Sarah have Bitbucket access?	Yes. Sarah already has access to Bitbucket.

Does Prakash have Jenkins access?	Prakash profile not found in LDAP delegated directory of Crowd. Please contact Crowd team for onboarding.

Whom to reachout for Bitbucket, Jenkins, Crowd?	Returns manager, DG, and email for all 3 tools







