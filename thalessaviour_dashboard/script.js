/**
 * Thalessaviour Dashboard Script - LIVE VERSION
 * Connects to Python Backend for real-time accuracy
 */

const API_BASE = "http://localhost:8000/api";

// Tab Management
function showTab(tabId) {
    document.querySelectorAll('.tab-content').forEach(section => section.classList.remove('active'));
    document.querySelectorAll('.nav-item').forEach(nav => nav.classList.remove('active'));
    document.getElementById(tabId).classList.add('active');
    document.getElementById(`nav-${tabId}`).classList.add('active');
    
    // Auto-refresh data when switching to directory or overview
    if (tabId === 'overview') fetchStats();
    if (tabId === 'directory') fetchDonors();
}

// 1. Fetch Real Stats and Charts
async function fetchStats() {
    try {
        const response = await fetch(`${API_BASE}/stats`);
        const data = await response.json();

        // Update Metrics
        document.querySelector('.metric-red p.text-4xl').innerText = data.total_donors.toLocaleString();
        document.querySelector('.metric-navy p.text-4xl').innerText = data.active_bridges.toLocaleString();
        document.querySelector('.metric-slate p.text-4xl').innerText = data.total_donations.toLocaleString();

        renderCharts(data.blood_groups, data.cities);
    } catch (e) { console.error("Stats Error:", e); }
}

// 2. Fetch and Filter Donors (LIVE)
async function fetchDonors() {
    const bg = document.getElementById('bgFilter').value;
    const search = document.getElementById('donorSearch').value;
    
    const url = new URL(`${API_BASE}/donors`);
    if (bg && bg !== "All Blood Groups") url.searchParams.append('blood_group', bg);
    if (search) url.searchParams.append('search', search);

    try {
        const response = await fetch(url);
        const donors = await response.json();
        
        const tbody = document.querySelector('#directory table tbody');
        tbody.innerHTML = donors.map(d => `
            <tr class="border-b border-slate-50 hover:bg-rose-50/30 transition">
                <td class="p-6 font-bold text-slate-800">${d.first_name} ${d.last_name}</td>
                <td class="p-6"><span class="badge ${d.blood_group.includes('Positive') ? 'badge-pos' : 'badge-neg'}">${d.blood_group.toUpperCase()}</span></td>
                <td class="p-6 text-slate-500 font-medium">${d.area || ''}, ${d.city}</td>
                <td class="p-6 text-green-600 font-bold">${d.reliability_score}%</td>
                <td class="p-6 text-slate-400 font-bold">${d.last_donation_date || 'Never'}</td>
            </tr>
        `).join('');
    } catch (e) { console.error("Donor Fetch Error:", e); }
}

// 3. AI Agent Orchestration (LIVE)
async function runAgent() {
    const p_bg = document.getElementById('p_bg').value;
    const p_city = document.getElementById('p_city').value;
    const p_area = document.getElementById('p_area').value;
    
    const resultDiv = document.getElementById('agentResult');
    const responseDiv = document.getElementById('aiResponse');
    
    resultDiv.classList.remove('hidden');
    responseDiv.innerHTML = `<div class="flex items-center space-x-3 p-4"><div class="w-3 h-3 bg-[#e93d5d] rounded-full animate-bounce"></div><div class="w-3 h-3 bg-[#e93d5d] rounded-full animate-bounce" style="animation-delay: 0.1s"></div><div class="w-3 h-3 bg-[#e93d5d] rounded-full animate-bounce" style="animation-delay: 0.2s"></div><span class="text-slate-400 font-bold ml-2">Orchestrating Live Network...</span></div>`;
    
    try {
        const response = await fetch(`${API_BASE}/assign`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({blood_group: p_bg, city: p_city, area: p_area})
        });
        const data = await response.json();
        
        if (data.error) {
            responseDiv.innerHTML = `<p class="text-red-500 font-bold">${data.error}</p>`;
            return;
        }

        responseDiv.innerHTML = `
            <div class="bg-rose-50 p-6 rounded-2xl border border-rose-100 mb-6">
                <h4 class="text-[#e93d5d] font-black mb-3 tracking-widest uppercase text-xs">AI Executive Summary</h4>
                <div class="text-slate-700 prose prose-sm max-w-none">${data.report.replace(/\n/g, '<br>')}</div>
            </div>
            
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                ${data.donors.slice(0, 2).map(d => `
                    <div class="p-5 bg-white rounded-2xl shadow-sm border border-slate-100">
                        <span class="text-[10px] font-black text-slate-400 uppercase tracking-widest">Selected Contact</span>
                        <p class="font-black text-slate-800 text-lg mt-1">${d.first_name} ${d.last_name}</p>
                        <p class="text-xs text-green-500 font-bold">${d.reliability_score}% Reliability</p>
                    </div>
                `).join('')}
            </div>

            <div class="mt-8 pt-6 border-t border-slate-100 flex justify-between items-center">
                <span class="text-xs font-bold text-slate-400">Bridge ID: ${data.bridge_id.substring(0,8).toUpperCase()}</span>
                <span class="badge badge-pos">SYSTEM SYNCHRONIZED</span>
            </div>
        `;
    } catch (e) { responseDiv.innerHTML = `<p class="text-red-500">Failed to communicate with Agent Server.</p>`; }
}

// Rendering Charts
let bgChart, cityChart;
function renderCharts(bloodGroups, cities) {
    if (bgChart) bgChart.destroy();
    if (cityChart) cityChart.destroy();

    const ctxBg = document.getElementById('bloodGroupChart').getContext('2d');
    bgChart = new Chart(ctxBg, {
        type: 'doughnut',
        data: {
            labels: Object.keys(bloodGroups),
            datasets: [{
                data: Object.values(bloodGroups),
                backgroundColor: ['#e93d5d', '#2d3748', '#64748b', '#ff8787', '#3bc9db', '#fecaca', '#a5f3fc'],
                borderWidth: 0,
                hoverOffset: 25
            }]
        },
        options: { cutout: '75%', plugins: { legend: { position: 'bottom', labels: { font: { weight: '800', size: 10 } } } } }
    });

    const ctxCity = document.getElementById('cityChart').getContext('2d');
    cityChart = new Chart(ctxCity, {
        type: 'bar',
        data: {
            labels: Object.keys(cities),
            datasets: [{
                label: 'Active Donors',
                data: Object.values(cities),
                backgroundColor: '#e93d5d',
                borderRadius: 12,
                barThickness: 30
            }]
        },
        options: { 
            scales: { y: { beginAtZero: true, grid: { display: false } }, x: { grid: { display: false } } },
            plugins: { legend: { display: false } }
        }
    });
}

// Initial Load
window.onload = () => {
    fetchStats();
    // Add event listeners for directory filters
    document.getElementById('donorSearch').addEventListener('input', fetchDonors);
    document.getElementById('bgFilter').addEventListener('change', fetchDonors);
};
