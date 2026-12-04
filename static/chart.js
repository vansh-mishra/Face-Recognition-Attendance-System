const chart = document.querySelector('#chart');
const present = Number(chart.dataset.present);
new Chart(chart,{type:'doughnut',data:{labels:['Present','Absent'],datasets:[{data:[present,Number(chart.dataset.total)-present],backgroundColor:['#205d54','#dc9e7d']}]},options:{maintainAspectRatio:false,cutout:'73%'}});
