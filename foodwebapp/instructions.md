You are an expert full-stack developer and AI engineer. I need you to build a complete, working codebase for a "Food Webapp" that analyzes food images and allows users to chat about their meals.

### Tech Stack
* **Frontend:** React + Vite (use TailwindCSS for styling)
* **Backend:** FastAPI (Python)
* **AI Integration:** Google Gemini API (using the official Google GenAI SDK)

### Core Functionality
1.  **Image Upload:** The user uploads a picture of their food via the React frontend.
2.  **Nutritional Label Generation:** Upon upload, the backend sends the image to the Gemini API. The AI must return a structured nutritional label strictly based on the FDA's guidelines (Reference: https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label). 
3.  **Natural Chat Interface:** After the initial label is generated, the user can have a back-and-forth, conversational chat with the AI about that specific food. The conversation should feel smooth and natural.
4.  **Strict Factual Grounding:** The AI must NEVER make educational guesses. It must only respond using researched, factual information.

### Backend Requirements (FastAPI)
* Create a `main.py` that sets up the FastAPI server, handles CORS, and configures the Gemini API client.
* Implement an endpoint (e.g., `/api/analyze-food`) that accepts an image file upload.
* Implement a chat endpoint (e.g., `/api/chat`) that maintains conversation history.
* **Crucial - The System Prompt:** In the backend code where you initialize the Gemini model, you MUST include a strict system prompt that enforces the following rules for Gemini:
    * "You are an expert nutritionist assistant."
    * "When provided with an image of food, your first response must be a structured nutrition label formatted strictly according to the FDA guidelines (https://www.fda.gov/food/nutrition-facts-label/how-understand-and-use-nutrition-facts-label)."
    * "You must maintain a natural, conversational tone in all follow-up interactions."
    * "Under no circumstances should you make educational guesses or hallucinate data. If you do not know the exact nutritional value or fact, state that clearly. Rely strictly on established nutritional databases and factual, researched information."

### Frontend Requirements (React + Vite)
* Create a clean, modern, and mobile-responsive UI.
* Implement an image upload component with a preview.
* Build a chat interface that displays the AI's responses (including the initial FDA label) and allows the user to type follow-up questions.
* Manage state for the conversation history and loading states while the API processes requests.

### Expected Deliverables
Please provide the complete implementation step-by-step:
1.  **Project Setup:** The exact terminal commands to initialize the Vite project and set up the FastAPI Python environment (including necessary `pip` and `npm` packages).
2.  **Backend Code:** The complete `main.py` file and any necessary requirement files.
3.  **Frontend Code:** The core React components (e.g., `App.jsx`, a `Chat` component, an `ImageUpload` component) and the `tailwind.config.js` file.
4.  **Run Instructions:** How to start both the Vite development server and the FastAPI server concurrently.

Ensure all code is production-ready, handles errors gracefully (e.g., if the Gemini API fails), and is heavily commented to explain the integration points.