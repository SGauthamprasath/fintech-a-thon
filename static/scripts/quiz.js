document.addEventListener('DOMContentLoaded', function () {
    console.log("DOM fully loaded"); // Debugging: Check if DOM is loaded

    const questionElement = document.getElementById('question');
    const scoreElement = document.getElementById('score');
    const streakElement = document.getElementById('streak');
    const livesElement = document.getElementById('lives');
    const difficultyElement = document.getElementById('difficulty');

    console.log("Question Element:", questionElement); // Debugging: Check if element exists
    console.log("Score Element:", scoreElement); // Debugging: Check if element exists
    console.log("Streak Element:", streakElement); // Debugging: Check if element exists
    console.log("Lives Element:", livesElement); // Debugging: Check if element exists
    console.log("Difficulty Element:", difficultyElement); // Debugging: Check if element exists

    if (!questionElement || !scoreElement || !streakElement || !livesElement || !difficultyElement) {
        console.error("One or more elements are missing in the DOM!");
        return;
    }

    let correctAnswer; // Store the correct answer index for checking

    // Fetch initial question
    fetchQuestion();

    function fetchQuestion() {
        fetch('/get_quiz_question')
            .then(response => response.json())
            .then(data => {
                console.log("Data:", data); // Debugging: Check the data
    
                // Update UI with new question data
                document.getElementById('question').innerText = data.question;
                document.getElementById('score').innerText = data.score;
                document.getElementById('streak').innerText = data.streak;
                document.getElementById('lives').innerText = data.lives;
                document.getElementById('difficulty').innerText = data.difficulty;
    
                // Display the explanation
                document.getElementById('explanation').innerText = data.risk_explanation;
    
                // Store correct answer
                correctAnswer = data.correct_answer;
    
                // Generate option buttons dynamically
                const optionsDiv = document.getElementById('options');
                optionsDiv.innerHTML = ''; // Clear previous options
                data.options.forEach((option, index) => {
                    const button = document.createElement('button');
                    button.className = 'btn btn-light answer-btn';
                    button.innerText = option;
                    button.onclick = () => checkAnswer(index);
                    optionsDiv.appendChild(button);
                });
            })
            .catch(error => {
                console.error('Error fetching question:', error);
                alert('Failed to load quiz question.');
            });
    }

    function checkAnswer(userAnswer) {
        fetch('/submit_quiz_answer', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ answer: userAnswer, correct_answer: correctAnswer })
        })
            .then(response => response.json())
            .then(data => {
                // Update UI with new state
                scoreElement.innerText = data.score;
                streakElement.innerText = data.streak;
                livesElement.innerText = data.lives;
                difficultyElement.innerText = data.difficulty;

                if (userAnswer === correctAnswer) {
                    alert('Correct! +10 points!');
                } else {
                    alert('Wrong!');
                }

                if (data.game_over) {
                    alert("Game Over!\nYour Score: " + data.score);
                }

                // Fetch next question
                fetchQuestion();
            })
            .catch(error => {
                console.error('Error submitting answer:', error);
                alert('Failed to submit answer.');
            });
    }
});