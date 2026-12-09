<div align="center">

<img src="docs/images/hero_banner.png" alt="AirTutor Pro: learning mathematics by writing in the air" width="100%">

<br>

**An AI-powered mathematics tutor for children.**
The child writes the answer in the air with one hand. An ordinary webcam follows the hand, a convolutional neural network reads the digit, and the tutor responds with feedback, voice and points.

<br>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.21.0-FF6F00?logo=tensorflow&logoColor=white)
![Keras](https://img.shields.io/badge/Keras-3.15.1-D00000?logo=keras&logoColor=white)
![MediaPipe](https://img.shields.io/badge/MediaPipe-1.2.3-0097A7)
![OpenCV](https://img.shields.io/badge/OpenCV-5.1-5C3EE8?logo=opencv&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
![Runs locally](https://img.shields.io/badge/Runs-100%25%20locally-2EA44F)
![Digits](https://img.shields.io/badge/Digits-English%20%7C%20Arabic--Indic-FFC629)

[Overview](#overview) &nbsp;·&nbsp;
[Features](#features) &nbsp;·&nbsp;
[How it works](#how-it-works) &nbsp;·&nbsp;
[Results](#results) &nbsp;·&nbsp;
[Explainable AI](#explainable-ai) &nbsp;·&nbsp;
[Getting started](#getting-started) &nbsp;·&nbsp;
[Team](#team)

</div>

---

## At a Glance

<div align="center">

| 5 | 2 | 21 | 99.14% | 99.28% | 100% |
|:---:|:---:|:---:|:---:|:---:|:---:|
| difficulty levels,<br>from addition to shapes | writing systems<br>`123` and `١٢٣` | hand points<br>tracked per frame | Arabic digit<br>test accuracy | English digit<br>test accuracy | local, no cloud,<br>no stored video |

</div>

---

## Overview

**AirTutor Pro** turns the space in front of a webcam into a writing board. The child **pinches** two fingers to draw, **lifts** them to stop, and **shows two fingers** to check the answer. No touch screen, pen tablet or special hardware is needed.

The system reads **English and Arabic-Indic digits**, recognises **drawn shapes**, **explains why** it read a digit the way it did, can **learn a user's own hand gestures**, and **chooses the next question** according to an estimate of what each student has mastered. A teacher dashboard and a protected parent page complete the picture.

<table>
<tr>
<td width="33%" valign="top">

**The problem**

Paper practice gives no immediate feedback. Multiple-choice apps let a child guess without ever writing the number. Handwriting tools need a touch screen or pen tablet, which not every home or classroom has.

</td>
<td width="33%" valign="top">

**The idea**

Write the answer in the air. The child practises the **shape of the number** and the **calculation** at the same time, with only a computer and a webcam.

</td>
<td width="33%" valign="top">

**Who it is for**

**Children** practise by writing and collect stars, badges and certificates.
**Teachers** follow the class and see who needs practice.
**Parents** follow their own child with a secret number.

</td>
</tr>
</table>

<div align="center">

<img src="docs/images/home.png" alt="AirTutor Pro home screen" width="49%">
<img src="docs/images/play.png" alt="AirTutor Pro during play" width="49%">

<sub>Home screen (left) and a question being answered by writing in the air (right). Screens use a simulated camera image and sample student data.</sub>

</div>

---
---

## 📚 Project Documentation

All project documents are available below:

| Document | Description | Download |
|---|---|---|
| 📘 Project Report | Complete AirTutor Pro project report | [View PDF](Project-Documentation/AirTutor_Pro_Report.pdf) |
| 📊 Project Presentation | Official project presentation | [View Presentation](Project-Documentation/AirTutor_Pro_Presentation.pptx) |
| 📄 Grade Sheet | Project evaluation and grade sheet | [View PDF](Project-Documentation/AirTutor%20Pro%20Grade%20Sheet.pdf) |

> All project documentation is included in this repository and available for viewing and downloading.

---


## Features

| Area | Capability |
|---|---|
| **Input** | Draw in the air with a pinch, using a smoothed, glowing pen. The whole interface works without a mouse. |
| **Recognition** | Separate CNNs for English (MNIST) and Arabic-Indic (MADBase) digits, with answers of one or two digits. |
| **Reliability** | Below 60% confidence, the child is asked to write again instead of being marked wrong. |
| **Shapes** | Circle, square, triangle and star, plus an "other" class that says *this is not a shape*. |
| **Transparency** | A "why" button shows a heat map of the pixels that influenced the model's decision. |
| **Personalisation** | Train a small network on your own gestures. Fine-tune the digit models on your own air handwriting. |
| **Adaptive learning** | Bayesian Knowledge Tracing asks more about the skills a student has not yet mastered. |
| **Game** | Five levels, stars, nine badges, certificates, a leaderboard and a 90-second challenge. |
| **Adults** | Teacher dashboard, protected parent page, three report designs and CSV export. |
| **Privacy** | Runs entirely on the user's computer. Camera video is never stored. |

---

## How It Works

```mermaid
flowchart LR
    A["Ask<br/>The question appears<br/>and is spoken"] --> B["Write<br/>Pinch and draw<br/>in the air"]
    B --> C["Read<br/>The CNN recognises<br/>each digit"]
    C --> D["React<br/>Feedback, voice,<br/>points and stars"]
    D --> E["Adapt<br/>Mastery is updated<br/>for the next question"]
    E --> A
```

### From air stroke to digit

Strokes are drawn on a separate black canvas. When the student asks for a check, the canvas goes through the steps below, so that air writing looks like the pictures the network was trained on.

<div align="center">

<img src="docs/images/pipeline.png" alt="From air stroke to digit: air stroke, find the digit, 28x28 picture, probabilities" width="90%">

<sub>A real run of the Arabic model on a drawn ٧ (seven).</sub>

</div>

1. **Find the digits.** OpenCV finds the outer contours. Boxes that overlap horizontally by more than 30% are merged, tiny marks are ignored, and digits are read left to right (one or two digits).
2. **Prepare each digit:**

| Step | English digits | Arabic digits |
|---|---|---|
| Margin | Proportional to the digit size | 6 pixels |
| Line thickening | Always applied | Only for very large digits (over 300 px) |
| Resize | Longest side becomes 20 px | Longest side becomes 20 px |
| Placement in 28 × 28 | Shifted to the centre of mass | Centred |
| Special case | | A small dot (under 60 px) is read as zero |

3. **Predict** with the CNN and return the probabilities.
4. **Decide.** If any digit has confidence below **60%**, the program asks the child to write again, so an unclear drawing is never counted as a mathematical mistake.

---

## Hand Tracking and Gestures

[MediaPipe Hand Landmarker](https://arxiv.org/abs/2006.10214) returns **21 points** of the hand in every frame. AirTutor Pro turns them into commands using **distances between points**, so the rules keep working when the hand is nearer, farther or rotated.

<div align="center">

<img src="docs/images/gesture_icons.png" alt="The six gestures: draw, pause, check, clear, menu, repeat" width="85%">

</div>

| Gesture | Command | How the rules recognise it | Held for |
|:---:|---|---|:---:|
| 🤏 | **Draw** | Pinch ratio below the threshold | immediate |
| 🖐 | **Pause** | Any other hand shape | immediate |
| ✌️ | **Check answer** | Only the index and middle fingers are open | 12 frames |
| ✊ | **Clear board** | All four fingers closed | 15 frames |
| 🖖 | **Open menu** | Index, middle and ring fingers open | 18 frames |
| 👍 | **Repeat question** | Available with the custom gesture model | 15 frames |

**Drawing with a pinch**

```
r = d(4, 8) / d(0, 9)        thumb tip to index tip, divided by the palm length
```

Drawing **starts** when `r < 0.35` and **continues** while `r < 0.55`. Two thresholds prevent the line from breaking when the fingers move slightly. A finger counts as **open** when its tip is more than **1.1 times** farther from the wrist than the joint two points below it.

Holding a command for several frames, shown by a progress indicator, avoids accidental actions. Outside the board, the index finger acts as a **cursor**: resting on a button for **1.2 seconds** presses it.

<details>
<summary><b>Custom gesture model</b> (train a network on your own hand)</summary>

<br>

Besides the geometric rules, the application can train a network on the user's own hand. The student records each gesture inside the program, the model is trained in the background, and its accuracy is reported next to the rules.

```mermaid
flowchart LR
    A["21 points<br/>from MediaPipe"] --> B["Normalise<br/>wrist at the origin,<br/>divided by palm length"]
    B --> C["42 numbers<br/>x and y of every point"]
    C --> D["Augment<br/>8 extra copies<br/>of each sample"]
    D --> E["Classify<br/>6 gestures"]
```

<div align="center">
<img src="docs/images/gesture_net.png" alt="Gesture network: Input 42, Dense 64, Dropout 0.2, Dense 32, Softmax 6" width="85%">

<sub>A compact network with 5,030 parameters, trained for 25 epochs.</sub>
</div>

- **Augmentation:** rotation up to about 25 degrees, stretching up to 10%, slight noise, and mirroring of half the copies so the other hand is covered too.
- **Honest testing:** Round 1 (60 frames per gesture) is used only for training. Round 2 (60 more frames per gesture) is used only for testing. The network and the rules are then scored on the five gestures both know.
- **Safety rules:** a prediction under 70% confidence is treated as Pause, the decision is the majority of the last three frames (no flicker), and the rule-based menu gesture always works, so the user can never get stuck.

</details>

---

## System Architecture

The program is divided into a camera loop, an application engine that holds all the game logic, and a browser interface.

```mermaid
flowchart TD
    CAM["Webcam<br/>frames resized to 960 px wide"] --> HT["Hand tracking<br/>MediaPipe: 21 points, one hand"]
    HT --> GS["Gestures<br/>geometric rules or own network"]
    GS --> ENG

    subgraph ENG["Application engine (Python)"]
        direction LR
        CV["Air canvas<br/>glowing pen strokes"]
        REC["Recognisers<br/>digits and shapes"]
        XAI["Explanations<br/>heat maps on request"]
        TUT["Tutor<br/>questions, scoring,<br/>Knowledge Tracing"]
    end

    ENG <--> SRV["Local web server<br/>127.0.0.1: video stream and JSON state"]
    SRV <--> UI["Browser interface<br/>game, AI Lab, dashboard, evaluation"]
    ENG <--> FILES[("Local files<br/>students, models, reports, PINs")]
```

<details>
<summary><b>What happens to every camera frame</b></summary>

<br>

| # | Step | What the program does | Done with |
|:-:|---|---|---|
| 1 | Capture | Reads a frame from the webcam | OpenCV |
| 2 | Prepare | Mirrors the frame, resizes it to 960 px wide, converts the colours | OpenCV |
| 3 | Find the hand | Returns the 21 points of one hand (video mode) | MediaPipe |
| 4 | Understand | Recognises the gesture, moves the pen or presses a button | Rules or gesture network |
| 5 | Draw | Adds the glowing air writing to the picture | OpenCV, NumPy |
| 6 | Show | Sends the picture as JPEG and the game state as JSON to the browser | Python web server |

</details>

> **Privacy by design.** Everything runs on the user's computer, and the server only answers requests addressed to that computer. Camera video is **not stored**. Digit images are saved only during data collection in the AI Lab, gesture recordings are saved as point coordinates, and student progress stays in a local file.

---

## AI Components

| Component | Technique | Data |
|---|---|---|
| Hand tracking | MediaPipe Hand Landmarker (pre-trained) | Pre-trained by Google |
| English digits | Convolutional neural network | MNIST |
| Arabic digits | CNN, compared with a simple network | MADBase |
| Drawn shapes | CNN with 5 classes | Quick, Draw! |
| Own gestures | Small neural network on hand points | Recorded inside the application |
| Air handwriting | Fine-tuning of the digit networks | Collected in the AI Lab |
| Explanations | Occlusion sensitivity | No training needed |
| Student model | Bayesian Knowledge Tracing | Each student's first attempts |

**Built in this project:** the air canvas and gesture control, digit preparation, the Arabic digit comparison, the shape and gesture networks, the explanation screen, the student model, the game and the interface.
**Reused:** the pre-trained MediaPipe hand model, public datasets (MNIST, MADBase, Quick, Draw!) and open-source libraries.

---

## Results

| Model | Test data | Parameters | Test accuracy |
|---|---|:-:|:-:|
| English digits, CNN | MNIST test set | n/a | **99.28%** |
| Arabic digits, **CNN (selected)** | MADBase, 10,000 images | 225,034 | **99.14%** |
| Arabic digits, simple network | MADBase, 10,000 images | 101,770 | 98.39% |

### Arabic digits: MADBase

The Arabic model was trained on the MADBase dataset: 60,000 training images and 10,000 test images. Arabic-Indic digits have different shapes from English digits, so they need their own model.

<div align="center">

<img src="docs/images/mnist_arabic.png" alt="MADBase test images, digits 0 to 9" width="85%">

<sub>Test images from MADBase, digits 0 to 9 from left to right. The first column is zero: a dot, enlarged to fill the picture.</sub>

</div>

### CNN versus simple network

To measure the value of convolution, both networks were trained in the same way: the same random rotation (0.05), translation (0.08) and zoom (0.1), the Adam optimiser, batches of 128, 8 epochs and 10% of the training data kept for validation.

<div align="center">

<img src="docs/images/cnn_arch.png" alt="Architecture of the selected CNN" width="90%">

<sub>Architecture of the selected CNN.</sub>

<br><br>

<img src="docs/images/cnn_vs_simple.png" alt="Validation accuracy per epoch: CNN versus simple network" width="85%">

</div>

The CNN's test error rate is **0.86%**, against **1.61%** for the simple network: about **47% fewer errors**. The convolution layers learn local strokes and curves, which a network of dense layers alone does not exploit.

### Confusion matrix

<div align="center">

<img src="docs/images/confusion.png" alt="Confusion matrix on the 10,000 MADBase test images" width="75%">

<sub>10,000 test images, 86 errors. Recall ranges from 97.0% (digit 0) to 99.9% (digit 7).</sub>

</div>

The hardest pair is **0 and 5**. The Arabic zero is a dot and the Arabic five is a small round shape, so some handwritten samples look almost alike. In the application, a dedicated dot rule handles a small zero directly.

### Shape network

Trained on Google's Quick, Draw! drawings (10,000 per class, 1,000 per class kept for testing). A fifth class, built from lines, squiggles and zigzags, teaches the model to say *this is not a shape*. Training pictures pass through the same framing function as camera input, and 30% of them are thickened to cover different line widths.

`Augment → Conv 32 → Conv 64 → Dropout 0.3 → Dense 128 → Softmax 5` · 224,389 parameters · 6 epochs · predictions below 60% are not accepted.

<div align="center">

<img src="docs/images/shapes.png" alt="Drawing a triangle in the air" width="75%">

<sub>Drawing a triangle in the air (simulated camera input).</sub>

</div>

---

## Explainable AI

A network normally gives only an answer. The **"why" button** shows which parts of the written digit mattered, using **occlusion sensitivity**: part of the picture is hidden, the model is asked again, and the change in its confidence is measured.

```mermaid
flowchart LR
    A["Hide<br/>a 7x7 square<br/>of the digit"] --> B["Predict<br/>the same class again"]
    B --> C["Measure<br/>how much the<br/>confidence falls"]
    C --> D["Repeat<br/>at all 784 positions"]
    D --> E["Colour<br/>average fall<br/>for every pixel"]
```

```
drop = max(0, log p_before − log p_after)
```

The logarithm makes small changes visible even when the model is very certain. Only the written pixels are coloured: **red** means important and **blue** means less important. A white square marks the position whose removal lowered the confidence most.

<div align="center">

<img src="docs/images/xai_examples.png" alt="Real importance maps on MADBase test images" width="90%">

<sub>Real outputs of the Arabic model on MADBase test images. The numbers show confidence before, and with the boxed square hidden.</sub>

<br><br>

<img src="docs/images/xai_app.png" alt="The explanation screen inside the application" width="75%">

<sub>The same explanation inside the application (simulated camera input).</sub>

</div>

---

## Learning from Air Handwriting

Writing in the air is not the same as writing on paper: lines are shakier and shapes are larger. The **AI Lab** asks the user for digits and saves the prepared 28 × 28 pictures. The script `finetune.py` then adapts the digit networks to this new style.

<div align="center">

<img src="docs/images/ai_lab.png" alt="After checking, the application shows the picture the model saw and its probabilities" width="85%">

<sub>After checking, the application shows the picture the model saw and its probabilities (simulated camera input).</sub>

</div>

| Item | Setting |
|---|---|
| Minimum data | 40 air-written pictures for each language |
| Starting point | A copy of the existing digit model |
| Training mix | 4,000 original images and 2,000 samples drawn from the air images |
| Optimiser | Adam with a small learning rate (0.0001), 3 epochs |
| Testing with 3 or more people | Leave one person out: test on someone the model has not seen |
| Testing with fewer people | 5-fold cross-validation |

> **Adoption rule.** The tuned model replaces the old one only if its accuracy on air writing improves **and** its accuracy on the original test set falls by no more than one point. This protects against forgetting.

---

## Adaptive Learning with Knowledge Tracing

A teacher cannot see what a student knows, only whether answers are right. **Bayesian Knowledge Tracing** keeps, for each operation, the probability `L` that the student has mastered it, and updates it after every question using the first attempt only.

```
After a correct answer:    P = L(1−S) / [ L(1−S) + (1−L)G ]
After a wrong answer:      P = L·S    / [ L·S    + (1−L)(1−G) ]
Chance of learning:        L′ = P + (1−P)·T
```

| Parameter | Value |
|---|:-:|
| Initial mastery L₀ | 0.30 |
| Learning T | 0.15 |
| Slip S (knows, but errs) | 0.10 |
| Guess G (lucky answer) | 0.15 |
| Mastered from | 0.95 |

<div align="center">

<img src="docs/images/bkt_chart.png" alt="Mastery estimate for two example students" width="80%">

<sub>Computed with the project's own function for two example answer sequences. The dashed line is the mastery level of 95%.</sub>

</div>

**Choosing the next question:** `weight(operation) ∝ 0.15 + (1 − L)`

For example, with mastery of 90% in addition, 60% in subtraction and 20% in multiplication, the next question is addition with probability 14%, subtraction 31% and multiplication 54%. Weak skills appear more often, while strong ones are still reviewed. The four parameters were chosen by hand, because there is not yet enough student data to learn them.

---

## Game and Motivation

| Level | Operations | Points per correct answer |
|---|---|:-:|
| Easy | Addition with numbers up to 5 | 10 |
| Medium | Addition and subtraction | 20 |
| Hard | Addition, subtraction, multiplication | 30 |
| Expert | All four operations | 40 |
| Shapes | Circle, square, triangle, star | 10 |

A standard round has **five questions** with **two attempts** each, and a **90-second challenge** mode is also available. Rounds award up to **three stars**, students collect **nine badges**, and a perfect round earns a **certificate**.

<div align="center">

<img src="docs/images/round_result.png" alt="Result of a perfect round" width="48%">
<img src="docs/images/certificate.png" alt="The certificate" width="48%">

<br>

<img src="docs/images/profile.png" alt="A student profile with points, badges and progress" width="48%">

<sub>Result of a perfect round, the certificate, and a student profile with points, badges and progress.</sub>

</div>

---

## Teachers, Parents and Security

| User | Opens with | Can see and do |
|---|---|---|
| **Child** | Their name | Play, view achievements and open the report of the round |
| **Teacher** | The teacher's number | See the whole class; create, change or remove each parent's number |
| **Parent** | The number of their child | See their own child's page only |

### Teacher dashboard and reports

The dashboard shows class accuracy for each operation, points out the class's weakest operation, lists students from lowest accuracy, and shows each student's mastery estimates. After a round, the student can open a personal report in one of **three designs**. Results are also saved as a CSV file that opens in spreadsheet programs.

<div align="center">

<img src="docs/images/dashboard.png" alt="Teacher dashboard" width="60%">

<sub>Teacher dashboard, opened with the teacher's secret number (sample data).</sub>

<br><br>

<img src="docs/images/reports.png" alt="The three report designs: Space journey, Treasure map, Hero card" width="90%">

<sub>The three report designs: Space journey, Treasure map and Hero card (sample data).</sub>

</div>

### Parent page

The parent page answers a simple question: *how is my child doing, and what should we practise?* It shows points, rounds, accuracy and longest streak, advice on the weakest operation, accuracy per operation, Knowledge Tracing mastery, recent rounds and earned badges.

<div align="center">

<img src="docs/images/parent_pad.png" alt="The number pad, which also works with the hand" width="30%">
<img src="docs/images/parent_view.png" alt="A parent's view of one child" width="62%">

<sub>The number pad, which also works with the hand (left), and a parent's view of one child (right, sample data).</sub>

<br><br>

<img src="docs/images/access.png" alt="Giving access to parents inside the teacher dashboard" width="60%">

<sub>The teacher creates, changes or removes each parent's number (sample data).</sub>

</div>

### How the secret numbers are protected

| Protection | How it works |
|---|---|
| Checked by the program | Student data is sent to the browser only after the Python program accepts the number |
| Never saved as typed | Only a salted PBKDF2-SHA256 hash (100,000 iterations) is stored in `pins.json` |
| Limited tries | Five wrong numbers lock that access for 60 seconds |
| Closing the page | The information shown is removed from the screen |
| Separate numbers | A parent's number does not open another child or the teacher dashboard |

---

## Tech Stack

| Layer | Technology |
|---|---|
| **Language** | Python 3.12.10 |
| **Deep learning** | TensorFlow 2.21.0 · Keras 3.15.1 |
| **Computer vision** | MediaPipe 1.2.3 · OpenCV (contrib) 5.1.0.95 · NumPy |
| **Server** | Python standard library (`http.server`, `threading`, `json`, `csv`, `hashlib`, `hmac`, and others) |
| **Interface** | HTML · CSS · JavaScript (no front-end framework) · SVG · Google Fonts (Baloo Bhaijaan 2, IBM Plex Sans Arabic) |
| **Voice** | Windows PowerShell with `System.Speech` |
| **Development** | Visual Studio Code · `venv` and `pip` |

---

## Project Structure

```
AirTutor-Pro/
├── airtutor_pro.py        Main program: engine, games, server and camera
├── index.html             Browser interface
├── access.py              Secret numbers of the teacher and parents
├── airtutor6.py           Digit preparation, gesture rules, voice and results
├── explain.py             Occlusion-sensitivity explanations
├── mastery.py             Bayesian Knowledge Tracing
├── gesture_ai.py          Gesture features, training and evaluation
├── report_designs.py      The three student report designs
├── train.py               Trains the English digit model
├── train_arabic.py        Trains the Arabic digit model
├── train_shapes.py        Trains the shape model
├── finetune.py            Adapts the models to air handwriting
│
├── hand_landmarker.task   Pre-trained MediaPipe hand model
├── digits.keras           English digit model (created by train.py)
├── arabic.keras           Arabic digit model (created by train_arabic.py)
├── shapes.keras           Shape model (created by train_shapes.py)
├── gesture.keras          Gesture model (created in the application)
├── gesture_data.npz       Recorded hand points
├── students.json          Student progress
├── comparison.json        Arabic model comparison
├── pins.json              Secret numbers, saved as hashes
│
└── docs/images/           Screenshots and figures used in this README
```

| AI technique | File |
|---|---|
| Pre-trained hand landmarker | `airtutor_pro.py` |
| Convolutional networks (digits, shapes) | `train.py`, `train_arabic.py`, `train_shapes.py` |
| Small dense network (gestures) | `gesture_ai.py` |
| Fine-tuning | `finetune.py` |
| Occlusion sensitivity | `explain.py` |
| Bayesian Knowledge Tracing | `mastery.py` |

---

## Getting Started

### Requirements

- A computer with a **webcam**. Windows is recommended, because spoken feedback uses the Windows speech engine.
- **Python 3.12**
- Good lighting and a plain background for the best hand tracking.

### Installation

```bash
git clone https://github.com/fatomhassan912345-ops/AirTutor-Pro.git
cd AirTutor-Pro
```

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

```bash
pip install tensorflow==2.21.0 keras==3.15.1 mediapipe==1.2.3 opencv-contrib-python==5.1.0.95 numpy
```

Make sure `hand_landmarker.task` (the pre-trained MediaPipe model) is in the project folder.

### Train the models (once)

```bash
python train.py            # creates the English digit model
python train_arabic.py     # creates the Arabic digit model
python train_shapes.py     # creates the shape model
```

### Run

```bash
python airtutor_pro.py
```

The browser interface opens on your own computer. Enter a name, choose a digit language and a level, and start writing in the air.

### Adapt the models to your handwriting (optional)

Collect air-written digits in the **AI Lab** inside the application, then run:

```bash
python finetune.py
```

---

## Limitations

| Limitation | Effect |
|---|---|
| Lighting and background | Poor light or a busy scene can reduce hand-tracking quality |
| Answer length | Answers are limited to one or two digits, written separately |
| Domain difference | Digit and shape models learn from paper or screen drawings, not from air writing. The AI Lab fine-tuning helps close this gap |
| Gesture evaluation | The second recording round is made by the same person, so it does not show how well the model fits other people |
| Knowledge Tracing | Its four parameters are set by hand and not yet fitted to student data |
| Secret numbers | They protect the screens, but the data files on the computer are not encrypted, a four-digit number is short, and the achievements page is open to everyone |
| Platform | Spoken feedback relies on the Windows speech engine |

---

## References

1. F. Zhang, V. Bazarevsky, A. Vakunov, A. Tkachenka, G. Sung, C.-L. Chang and M. Grundmann, "MediaPipe Hands: On-device real-time hand tracking," arXiv:2006.10214, 2020.
2. Y. LeCun, L. Bottou, Y. Bengio and P. Haffner, "Gradient-based learning applied to document recognition," *Proceedings of the IEEE*, vol. 86, no. 11, pp. 2278–2324, 1998.
3. S. Abdleazeem and E. El-Sherif, "Arabic handwritten digit recognition," *International Journal on Document Analysis and Recognition*, vol. 11, 2008. [doi:10.1007/s10032-008-0073-5](https://doi.org/10.1007/s10032-008-0073-5)
4. [Arabic Handwritten Digits Dataset](https://github.com/mloey/Arabic-Handwritten-Digits-Dataset)
5. M. D. Zeiler and R. Fergus, "Visualizing and understanding convolutional networks," *European Conference on Computer Vision*, 2014.
6. A. T. Corbett and J. R. Anderson, "Knowledge tracing: Modeling the acquisition of procedural knowledge," *User Modeling and User-Adapted Interaction*, vol. 4, pp. 253–278, 1994.
7. Google, [The Quick, Draw! Dataset](https://github.com/googlecreativelab/quickdraw-dataset) (CC BY 4.0).
8. [TensorFlow](https://www.tensorflow.org) and [Keras](https://keras.io).
9. [OpenCV](https://opencv.org), Open Source Computer Vision Library.

---

## Team

**Pioneers Team**, Information Technology Department, Borg El Arab Technological University.

| Member | Role | Responsibilities |
|---|---|---|
| **Fatma Mohammed Hassan** | Team Leader | Camera, hand tracking, air drawing and joining the team's code |
| **Bassant Magdy** | Assistant Team Leader | Reading and checking the answer, and the students module |
| **Mina Reda** | Team Member | AI models: training, evaluation, fine-tuning and heat maps |
| **Gasser Mohamed** | Team Member | Gesture model, Knowledge Tracing and voice |
| **Mohamed Shaaban** | Team Member | Teacher dashboard, parent page, reports and testing |
| **John Safwat Fikry** | Team Member | Front end, levels, shapes game and secret numbers |

**Supervisor:** Dr. Mohamed Abdelfattah. We would like to thank him for supervising this project.

---

## License

Add your chosen license here (for example, MIT). The Quick, Draw! dataset is published under CC BY 4.0, and MNIST, MADBase and MediaPipe have their own terms of use.

---

<div align="center">

**AirTutor Pro** · Write it in the air. Practice becomes play.

<sub>Pioneers Team · Borg El Arab Technological University · 2026</sub>

</div>
