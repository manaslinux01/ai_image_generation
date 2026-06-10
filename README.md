# Raver

## Project Overview

**Raver** is a powerful Marketing AI tool designed for small business owners. It assists in generating engaging text and images for posting on social media, making marketing easier and more efficient.

## Technology Stack

- **Front End:** React JS
- **Back End:** Python FastAPI
- **Database:** MySQL


## Installation

1. **Clone the repository:**
    ```bash
    git clone <<URL>>
    ```

2. **Install dependencies:**
    ```bash
    # For the backend
    pip install -r requirements.txt

    # For the frontend
    cd frontend
    npm install
    ```

3. **Set up the database:**
    - Create a MySQL database and update the database connection details in the backend configuration.

4. **Set up environment variables:**
    - Create a `.env` file in the root directory with the following credentials:

        ```env
        DB_HOST=your-database-host
        DB_PORT=your-database-port
        DB_USER=your-database-user
        DB_PASSWORD=your-database-password
        DB_NAME=your-database-name
        META_API_KEY=your-meta-developer-api-key
        META_SECRET_KEY=your-meta-developer-secret-key
        TWITTER_API_KEY=your-twitter-api-key
        TWITTER_API_SECRET_KEY=your-twitter-api-secret-key
        TWITTER_ACCESS_TOKEN=your-twitter-access-token
        TWITTER_ACCESS_TOKEN_SECRET=your-twitter-access-token-secret
        DISCORD_BOT_TOKEN=your-discord-bot-token
        DISCORD_CLIENT_ID=your-discord-client-id
        DISCORD_CLIENT_SECRET=your-discord-client-secret
        OPENAI_API_KEY=your-openai-api-key
        ```

5. **Run the backend:**
    ```bash
    uvicorn app.main:app --reload
    ```

6. **Run the frontend:**
    ```bash
    cd frontend
    npm start
    ```

## Usage

Once the server is running, you can access the frontend at `http://localhost:3000` and interact with the Raver application.

