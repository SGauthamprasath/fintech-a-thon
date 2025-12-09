document.getElementById('spamForm').addEventListener('submit', function (event) {
    event.preventDefault(); // Prevent the default form submission

    const phoneNumber = document.getElementById('phoneNumber').value;
    const audioFile = document.getElementById('audioFile').files[0];

    if (!phoneNumber && !audioFile) {
        alert("Please provide a phone number or upload an audio file.");
        return;
    }

    const formData = new FormData();
    if (phoneNumber) formData.append('phoneNumber', phoneNumber);
    if (audioFile) formData.append('file', audioFile);

    fetch('/process_audio', {
        method: 'POST',
        body: formData,
    })
    .then(response => {
        if (!response.ok) {
            throw new Error('Network response was not ok');
        }
        return response.json();
    })
    .then(data => {
        // Display results
        console.log("Response from server:", data.scam_result);

        document.getElementById('riskScore').innerText = data.risk_score || 'N/A';
        document.getElementById('scamStatus').innerText = data.scam_result || 'N/A';
        document.getElementById('explanationText').innerText = data.reason || 'N/A'
        document.getElementById('resultSection').style.display = 'block';
    })
    .catch(error => {
        console.error('Error:', error);
        alert('An error occurred while processing your request.');
    });
});