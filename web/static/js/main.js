// FitZone Client Side Scripts

document.addEventListener('DOMContentLoaded', function () {
    // Safely auto-dismiss flash alerts after 4 seconds
    const alerts = document.querySelectorAll('.alert-dismissible');
    alerts.forEach(function (alert) {
        setTimeout(function () {
            if (alert.isConnected && window.bootstrap) {
                bootstrap.Alert.getOrCreateInstance(alert).close();
            }
        }, 4000);
    });

    // Populate shared Renew Membership modal on Plans page
    const renewModal = document.getElementById('renewSubModal');
    if (renewModal) {
        renewModal.addEventListener('show.bs.modal', function (event) {
            const button = event.relatedTarget;
            if (!button) return;

            const subId = button.getAttribute('data-sub-id') || '';
            const memberName = button.getAttribute('data-member-name') || '';
            const planName = button.getAttribute('data-plan-name') || '';

            document.getElementById('renewSubId').value = subId;
            document.getElementById('renewMemberName').textContent = memberName;
            document.getElementById('renewCurrentPlan').textContent = planName;

            const select = document.getElementById('renewPlanSelect');
            if (select) {
                for (let i = 0; i < select.options.length; i++) {
                    if (select.options[i].getAttribute('data-plan-name') === planName) {
                        select.selectedIndex = i;
                        break;
                    }
                }
            }
        });
    }

    console.log("FitZone Gym Management Portal Loaded.");
});
