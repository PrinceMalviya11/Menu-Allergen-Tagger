document.addEventListener('DOMContentLoaded', () => {
    const dataNode = document.getElementById('dashboard-chart-data');
    if (!dataNode || typeof Chart === 'undefined') {
        return;
    }

    const chartData = JSON.parse(dataNode.textContent);

    const dietCtx = document.getElementById('dietChart');
    if (dietCtx) {
        new Chart(dietCtx, {
            type: 'doughnut',
            data: {
                labels: chartData.diet.labels,
                datasets: [{
                    data: chartData.diet.values,
                    backgroundColor: ['#198754', '#fd7e14', '#dc3545', '#6c757d'],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'bottom' } }
            }
        });
    }

    const allergenCtx = document.getElementById('allergenChart');
    if (allergenCtx) {
        new Chart(allergenCtx, {
            type: 'bar',
            data: {
                labels: chartData.allergens.labels,
                datasets: [{
                    label: 'Confirmed Positive Dishes',
                    data: chartData.allergens.values,
                    backgroundColor: ['#8b5cf6', '#0ea5e9', '#f59e0b'],
                    borderRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { y: { beginAtZero: true, ticks: { precision: 0 } } }
            }
        });
    }

    const reviewCtx = document.getElementById('reviewChart');
    if (reviewCtx) {
        new Chart(reviewCtx, {
            type: 'doughnut',
            data: {
                labels: chartData.review_split.labels,
                datasets: [{
                    data: chartData.review_split.values,
                    backgroundColor: ['#0d6efd', '#ffc107', '#20c997', '#adb5bd'],
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { position: 'bottom' } }
            }
        });
    }

    const restaurantCtx = document.getElementById('restaurantChart');
    if (restaurantCtx) {
        new Chart(restaurantCtx, {
            type: 'bar',
            data: {
                labels: chartData.restaurants.labels,
                datasets: [{
                    label: 'Dishes',
                    data: chartData.restaurants.values,
                    backgroundColor: '#0d6efd',
                    borderRadius: 6
                }]
            },
            options: {
                indexAxis: 'y',
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: { x: { beginAtZero: true, ticks: { precision: 0 } } }
            }
        });
    }
});
