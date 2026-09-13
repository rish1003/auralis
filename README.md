# Auralis

### An Intelligent Productivity & Wellbeing System

> **Plan gently. Focus clearly.**

Auralis is a desktop productivity and wellbeing system designed to bring **task planning, intelligent scheduling, focused execution, real-time computer vision monitoring, distraction control, and productivity analytics** into a single workflow.

Unlike conventional productivity applications that treat task management, timers, and analytics as separate features, Auralis follows a **closed-loop productivity model**:

**Plan → Schedule → Focus → Monitor → Adapt → Analyze**

The system operates locally on the user's device and is designed around modular components for real-time interaction, privacy, and maintainability.

---

## Overview

Traditional productivity tools often rely on manually created schedules and fixed timers. This can result in unrealistic workloads, missed deadlines, excessive distractions, and poor awareness of fatigue or declining focus.

Auralis addresses this by integrating:

- Task management
- Priority- and deadline-aware scheduling
- Structured focus sessions
- Real-time computer vision monitoring
- Gesture-based interaction
- Fatigue and behavioural signal detection
- Mobile-phone distraction detection
- Application and website blocking
- Gesture-controlled media playback
- Productivity analytics
- Break recommendations

The result is a unified environment where the system doesn't just tell the user **what to work on**, but also helps manage **how the work is executed**.

---

## Key Features

### Task Management

Create, edit, organize, and delete tasks with information such as:

- Task title
- Description
- Estimated duration
- Remaining duration
- Deadline
- Priority

Task progress is updated as focus sessions and scheduled blocks are completed.

---

### Intelligent Scheduling

Auralis includes a priority-based, constraint-aware scheduling engine.

The scheduler considers:

- Task priority
- Deadline proximity
- Remaining workload
- Daily work capacity
- User-defined scheduling weights

Tasks are divided into manageable work chunks and allocated across available days and time slots.

The scheduling process includes:

1. Collect active tasks
2. Check workload feasibility
3. Calculate task scores
4. Rank tasks
5. Divide work into chunks
6. Allocate daily capacity
7. Assign time slots
8. Generate scheduled blocks

This allows large tasks to be distributed across multiple sessions rather than requiring them to be completed in one block.

---

### Focus Sessions

Scheduled work can be converted into structured focus sessions.

The focus system supports:

- Start
- Pause
- Resume
- Completion
- Real-time timer tracking
- Task progress tracking
- Session history

Remaining task duration is updated as work is completed.

---

### Computer Vision Monitoring

Auralis uses the webcam for real-time behavioural monitoring.

The vision pipeline uses:

- **OpenCV** for video frame capture and processing
- **MediaPipe** for hand, face, and pose landmarks
- **TensorFlow Lite** for object detection

The system extracts:

- Hand landmarks
- Face landmarks
- Pose landmarks
- Eye openness
- Mouth opening
- Hand-to-face distance
- Head and shoulder alignment

These signals are processed over multiple frames to reduce noise and generate meaningful behavioural events.

---

### Fatigue & Behaviour Detection

Auralis monitors behavioural signals associated with reduced focus or fatigue, including:

- Eye closure
- Yawning
- Eye rubbing
- Nail biting
- Slouching
- Loss of engagement
- User presence/absence

When signals persist beyond defined thresholds, the system can generate behavioural or fatigue events and use them as inputs for the focus workflow.

---

### Gesture-Based Controls

Users can interact with parts of Auralis without manually clicking the interface.

Current gesture mappings include:

| Gesture | Action |
|---|---|
| Open palm | Start session |
| Fist | Pause session |
| Thumbs up | Play media |
| Peace sign | Mute sound |
| Call gesture | Mute notifications |
| Swipe | Navigate media |

Gestures are validated across multiple frames to reduce accidental activation.

---

### Distraction Control

Auralis includes an active focus guard that helps reduce digital distractions during focus sessions.

It can:

- Block selected applications
- Monitor restricted websites
- Close detected distracting browser sessions
- Detect mobile-phone usage through computer vision
- Generate distraction alerts

The focus guard runs continuously during an active focus session.

---

### Media Control

Media playback can be controlled through the application and gesture interactions.

Supported actions include:

- Play
- Pause
- Next track
- Previous track
- Mute audio
- Mute notifications

This allows users to control their work environment without leaving a focus session.

---

### Productivity Analytics

Auralis records information from multiple parts of the system and uses it to generate productivity insights.

Tracked information includes:

- Total focus time
- Completed sessions
- Session completion rate
- Scheduled work blocks
- Task completion
- Fatigue events
- Distraction events
- Behavioural patterns

This creates a feedback loop between actual work behaviour and productivity planning.

---
