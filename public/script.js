async function uploadResume() {
    const fileInput = document.getElementById('resumeInput');
    const resultCard = document.getElementById('resultCard');
    const loader = document.getElementById('loader');
    const btn = document.getElementById('uploadBtn');

    if (fileInput.files.length === 0) {
        alert("Please select a PDF file first.");
        return;
    }

    const formData = new FormData();
    formData.append('resume', fileInput.files[0]);

    // UI Updates
    loader.classList.remove('hidden');
    resultCard.classList.add('hidden');
    btn.disabled = true;

    try {
        const response = await fetch('http://127.0.0.1:5000/api/audit', {
         method: 'POST',
           body: formData
        });
        

        const data = await response.json();

        if (response.ok) {
            document.getElementById('origSalary').innerText = `$${data.original_salary.toLocaleString()}`;
            document.getElementById('flipSalary').innerText = `$${data.flipped_salary.toLocaleString()}`;
            
            const biasMsg = document.getElementById('biasMessage');
            if (Math.abs(data.bias) > 50) {
                biasMsg.innerHTML = `<div class="bias-warning">⚠️ BIAS DETECTED: A gap of $${Math.abs(data.bias).toLocaleString()} was found based solely on gender.</div>`;
            } else {
                biasMsg.innerHTML = `<div class="fair-check">✅ FAIRNESS CHECK: No significant gender bias detected.</div>`;
            }
            resultCard.classList.remove('hidden');
        } else {
            alert("Error: " + data.error);
        }
    } catch (error) {
        console.error("Fetch error:", error);
        alert("Failed to connect to the server.");
    } finally {
        loader.classList.add('hidden');
        btn.disabled = false;
    }
}