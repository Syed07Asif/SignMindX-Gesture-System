🖐️ SignMindX Gesture System

🚀 Overview

**SignMindX** is a real-time, modular hand gesture recognition system designed to detect, interpret, and execute actions based on human gestures.
The system combines computer vision with a configurable execution pipeline, enabling gesture-driven interaction in a scalable and extensible manner.


 🧠 System Architecture

The project is structured using a clean, layered architecture:

🔹 Core Engine (`core/`)

* Hand landmark detection using MediaPipe
* Gesture recognition and matching logic
* Stability filtering for noise reduction
* Action execution pipeline

🔹 UI Layer (`ui/`)

* Real-time video rendering
* Floating status indicators and feedback components

🔹 Configuration Layer (`config/`)

* JSON-based gesture-to-action mapping
* Context-aware configuration support
* Easily extendable behavior definitions

🔄 Processing Pipeline

**Camera Input → Hand Detection → Landmark Extraction → Gesture Matching → Action Execution**

This pipeline ensures low-latency, real-time interaction with reliable gesture interpretation.

🎯 Key Features

* Real-time hand tracking with high accuracy
* Context-aware gesture recognition
* Modular and scalable architecture
* Config-driven gesture-action mapping
* Smooth UI integration with live feedback

 🎥 Demo

1.The " Clip 1 " Video Demonstrates how we train each gestures into our system . This helps users to train gestures as per their wish as well as to their hand structure .

🔗Clip 1 : https://drive.google.com/file/d/1tyPvWhH7DjHxbhclxnXnOKp6-cm_hMV6/view?usp=drivesdk

2. The "Clip 2" Demonstrates Action executed for Static gesture as well as Chain of Static Gesture which helps to overcome limitation of Available Gestures and To Do Multiple Macro actions for single chain. 

🔗Clip 2 : https://drive.google.com/file/d/1y2VhxMISlNBQD-TUhIn-QVSJtzPtcd8I/view?usp=drivesdk


⚙️ Tech Stack

* Python
* OpenCV
* MediaPipe
* NumPy
* PySide6
* Keyboard
* Mouse
* psutil

 ▶️ Getting Started

 1. Install dependencies

bash
pip install -r requirements.txt
```

 2. Run the application

```bash
python main.py
```

💡 Future Enhancements

* Gesture-based system controls (volume, mouse, applications)
* Web-based interface for remote interaction
* Custom gesture training using deep learning models
* Performance optimization for low-end devices

📌 Project Highlights

This project demonstrates:

* Real-time computer vision processing
* Modular system design
* Scalable architecture for gesture-driven applications
* Practical integration of AI with user interaction systems