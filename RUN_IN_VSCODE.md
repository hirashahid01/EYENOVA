# Run EyeNova AI in VS Code

On this laptop everything is already installed. Open the folder and press **Ctrl+Shift+B**.

## Everyday use
1. VS Code: **File → Open Folder…** → choose `EYENOVA-main`. Click **Yes, I trust the authors** if asked.
2. Press **Ctrl+Shift+B** to run the app. The browser opens at http://localhost:8501.
3. To stop it, click in the terminal panel and press **Ctrl+C**. Answer **Y** if asked to end the batch job.

| I want to… | Do this |
|---|---|
| Run the app | **Ctrl+Shift+B** |
| Run it with the debugger (breakpoints) | **F5** → *EyeNova AI (run and open browser)* |
| Check every function and the camera | **Ctrl+Shift+P** → *Run Task* → *EyeNova: 4. Check every function and camera* |
| Run the automated tests (2–4 minutes) | *Run Task* → *EyeNova: 3. Run tests*, or the flask icon |
| Download the datasets again and retrain the models (about 2 minutes) | *Run Task* → *EyeNova: 5. Download datasets and train models* |

**After the project changes, stop the app and start it again.** Pressing Ctrl+Shift+B while an old copy is still running
only opens that old copy. Started with F5: stop with **Shift+F5**. Started with Ctrl+Shift+B: click the terminal, **Ctrl+C**.

Stop the app before you start it another way: only one copy can use port 8501.

## Camera
- **In the tests:** press **Turn on camera check** at the top of a test page and choose **Allow**. It shows whether your
  face is seen, your distance, the light and whether a second person is in view.
- **More exact distance:** sit at the measured distance and press **I measured it**.
- **Tests → System check** shows the camera and all functions on one page.
- The camera works at `http://localhost:8501`, not at an IP address. The first use needs internet for the face model.
- Only one program can use the camera at a time. Close Teams, Zoom or the Camera app first.

## First time on another computer
You need **Python 3.12** (python.org), **VS Code**, the **Python** extension and internet.
Copy the project without `.venv` and `data`, open the folder, then run the task
*EyeNova: 1. Setup (first time only)*. It takes a few minutes.

## Troubleshooting
| Problem | Fix |
|---|---|
| VS Code asks for an interpreter | **Ctrl+Shift+P** → *Python: Select Interpreter* → the one in `.venv` |
| Port 8501 already in use | Close the other EyeNova window or terminal, then start again |
| `ImportError: DLL load failed ... filename too long` | Move the folder to a short path such as `C:\Projects`, delete `.venv`, run task 1 |
| Camera permission was denied | Click the icon left of the address bar → allow the camera → reload |
| Grey picture with a laptop icon | The camera cover is closed. Slide the small switch at the camera above the screen |
| "No face seen" | Face the camera, switch on a light, and keep your whole face in the small picture |
