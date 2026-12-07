document.addEventListener("DOMContentLoaded", () => {
  const activitiesList = document.getElementById("activities-list");
  const activitySelect = document.getElementById("activity");
  const signupForm = document.getElementById("signup-form");
  const messageDiv = document.getElementById("message");
  const loginForm = document.getElementById("login-form");
  const userSession = document.getElementById("user-session");
  const dashboard = document.getElementById("dashboard");
  const authMessage = document.getElementById("auth-message");
  const signupContainer = document.getElementById("signup-container");
  const emailInput = document.getElementById("email");
  let accessToken = sessionStorage.getItem("accessToken");
  let currentUser = null;

  function showMessage(element, message, type) {
    element.textContent = message;
    element.className = type;
    element.classList.remove("hidden");
  }

  function clearMessage(element) {
    element.textContent = "";
    element.className = "hidden";
  }

  function authHeaders() {
    return { Authorization: `Bearer ${accessToken}` };
  }

  function renderSession() {
    const signedIn = currentUser !== null;
    loginForm.hidden = signedIn;
    userSession.hidden = !signedIn;
    signupContainer.hidden = !signedIn;
    dashboard.classList.toggle("hidden", !signedIn);

    if (!signedIn) {
      return;
    }

    document.getElementById("session-status").textContent =
      `Signed in as ${currentUser.username} (${currentUser.role})`;
    const dashboardContent = {
      student: "Student dashboard: view activities and manage your own registrations.",
      faculty: "Faculty dashboard: manage activity registrations for students.",
      administrator:
        "Administrator dashboard: manage activity registrations and school operations.",
    };
    dashboard.textContent = dashboardContent[currentUser.role];
    emailInput.readOnly = currentUser.role === "student";
    if (currentUser.role === "student") {
      emailInput.value = currentUser.username;
    } else {
      emailInput.value = "";
    }
  }

  async function loadSession() {
    if (!accessToken) {
      renderSession();
      return;
    }

    try {
      const response = await fetch("/auth/me", { headers: authHeaders() });
      if (response.status === 401) {
        throw new Error("Your session expired. Please sign in again.");
      }
      if (!response.ok) {
        throw new Error(`Unable to validate session (${response.status}).`);
      }
      currentUser = await response.json();
    } catch (error) {
      sessionStorage.removeItem("accessToken");
      accessToken = null;
      currentUser = null;
      showMessage(authMessage, error.message, "error");
      console.error("Error restoring session:", error);
    }
    renderSession();
  }

  // Function to fetch activities from API
  async function fetchActivities() {
    try {
      const response = await fetch("/activities");
      if (!response.ok) {
        throw new Error(`Request failed with status ${response.status}`);
      }
      const activities = await response.json();

      // Clear loading message
      activitiesList.innerHTML = "";
      activitySelect
        .querySelectorAll("option:not(:first-child)")
        .forEach((option) => option.remove());

      // Populate activities list
      Object.entries(activities).forEach(([name, details]) => {
        const activityCard = document.createElement("div");
        activityCard.className = "activity-card";

        const spotsLeft =
          details.max_participants - details.participants.length;

        // Create participants HTML with delete icons instead of bullet points
        const participantsHTML =
          details.participants.length > 0
            ? `<div class="participants-section">
              <h5>Participants:</h5>
              <ul class="participants-list">
                ${details.participants
                  .map(
                    (email) => `<li><span class="participant-email">${email}</span>${
                      currentUser && ["faculty", "administrator"].includes(currentUser.role)
                        ? `<button class="delete-btn" data-activity="${name}" data-email="${email}" aria-label="Unregister ${email}">Unregister</button>`
                        : ""
                    }</li>`
                  )
                  .join("")}
              </ul>
            </div>`
            : `<p><em>No participants yet</em></p>`;

        activityCard.innerHTML = `
          <h4>${name}</h4>
          <p>${details.description}</p>
          <p><strong>Schedule:</strong> ${details.schedule}</p>
          <p><strong>Availability:</strong> ${spotsLeft} spots left</p>
          <div class="participants-container">
            ${participantsHTML}
          </div>
        `;

        activitiesList.appendChild(activityCard);

        // Add option to select dropdown
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        activitySelect.appendChild(option);
      });

      // Add event listeners to delete buttons
      document.querySelectorAll(".delete-btn").forEach((button) => {
        button.addEventListener("click", handleUnregister);
      });
    } catch (error) {
      activitiesList.innerHTML =
        "<p>Failed to load activities. Please try again later.</p>";
      console.error("Error fetching activities:", error);
    }
  }

  // Handle unregister functionality
  async function handleUnregister(event) {
    const button = event.target;
    const activity = button.getAttribute("data-activity");
    const email = button.getAttribute("data-email");
    if (!accessToken) {
      showMessage(messageDiv, "Please sign in first.", "error");
      return;
    }

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/unregister?email=${encodeURIComponent(email)}`,
        {
          method: "DELETE",
          headers: authHeaders(),
        }
      );

      const result = await response.json();

      if (response.ok) {
        showMessage(messageDiv, result.message, "success");
        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        showMessage(messageDiv, result.detail || "An error occurred", "error");
      }

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      showMessage(messageDiv, "Failed to unregister. Please try again.", "error");
      console.error("Error unregistering:", error);
    }
  }

  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearMessage(authMessage);

    try {
      const response = await fetch("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          username: document.getElementById("username").value,
          password: document.getElementById("password").value,
        }),
      });
      const result = await response.json();
      if (!response.ok) {
        throw new Error(result.detail || "Unable to sign in.");
      }

      accessToken = result.access_token;
      sessionStorage.setItem("accessToken", accessToken);
      const sessionResponse = await fetch("/auth/me", { headers: authHeaders() });
      if (!sessionResponse.ok) {
        throw new Error("Unable to load your account details.");
      }
      currentUser = await sessionResponse.json();
      loginForm.reset();
      renderSession();
      await fetchActivities();
    } catch (error) {
      sessionStorage.removeItem("accessToken");
      accessToken = null;
      currentUser = null;
      renderSession();
      showMessage(authMessage, error.message || "Unable to sign in.", "error");
    }
  });

  document.getElementById("logout-button").addEventListener("click", () => {
    sessionStorage.removeItem("accessToken");
    accessToken = null;
    currentUser = null;
    renderSession();
    fetchActivities();
  });

  // Handle form submission
  signupForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const email =
      currentUser.role === "student" ? currentUser.username : emailInput.value;
    const activity = document.getElementById("activity").value;

    try {
      const response = await fetch(
        `/activities/${encodeURIComponent(
          activity
        )}/signup?email=${encodeURIComponent(email)}`,
        {
          method: "POST",
          headers: authHeaders(),
        }
      );

      const result = await response.json();

      if (response.ok) {
        showMessage(messageDiv, result.message, "success");
        signupForm.reset();

        // Refresh activities list to show updated participants
        fetchActivities();
      } else {
        showMessage(messageDiv, result.detail || "An error occurred", "error");
      }

      // Hide message after 5 seconds
      setTimeout(() => {
        messageDiv.classList.add("hidden");
      }, 5000);
    } catch (error) {
      showMessage(messageDiv, "Failed to sign up. Please try again.", "error");
      console.error("Error signing up:", error);
    }
  });

  // Initialize app
  loadSession().then(fetchActivities);
});
