const searchInput = document.getElementById("searchInput");

if (searchInput) {
    searchInput.addEventListener("input", function () {

        const searchText = this.value.toLowerCase();

        const taskCards = document.querySelectorAll(".task-card");

        taskCards.forEach(function (card) {

            const taskText = card.innerText.toLowerCase();

            if (taskText.includes(searchText)) {
                card.style.display = "block";
            } else {
                card.style.display = "none";
            }

        });

    });
}