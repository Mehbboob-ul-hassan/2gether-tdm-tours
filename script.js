document.addEventListener("DOMContentLoaded", () => {

    // CONTACT POPUP
    const openButton = document.getElementById("openContact");
    const closeButton = document.getElementById("closeContact");
    const modal = document.getElementById("contactModal");

    function openModal() {
        if (!modal) return;
        modal.classList.add("active");
        document.body.style.overflow = "hidden";
    }

    function closeModal() {
        if (!modal) return;
        modal.classList.remove("active");
        document.body.style.overflow = "";
    }

    openButton?.addEventListener("click", openModal);
    closeButton?.addEventListener("click", closeModal);

    modal?.addEventListener("click", event => {
        if (event.target === modal) closeModal();
    });

    document.addEventListener("keydown", event => {
        if (event.key === "Escape") closeModal();
    });

    // COMMON ROW REMOVAL
    document.addEventListener("click", event => {
        const button = event.target.closest(".remove-row");

        if (button) {
            button.closest(".edit-row, .contact-row, .section-row")?.remove();
        }
    });

    // GET CSRF TOKEN
    const csrfInput = document.querySelector('input[name="csrf_token"]');
    const csrfToken = csrfInput?.value || "";

    // AUTOMATIC LINK DETECTION
    async function detectLink(urlInput, nameInput, resultElement, profilePreview) {
        const url = urlInput.value.trim();

        if (!url) return;

        try {
            const response = await fetch("/admin/detect", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken
                },
                body: JSON.stringify({ url })
            });

            const data = await response.json();

            if (!response.ok) {
                if (resultElement) resultElement.textContent = data.error || "Invalid link";
                return;
            }

            if (data.type !== "other" && nameInput) {
                nameInput.value = data.name;
            }

            if (resultElement) {
                resultElement.textContent = data.type === "other"
                    ? "🌐 Website"
                    : "✓ Detected: " + data.name;
            }

            if (data.profile_photo && profilePreview) {
                profilePreview.src = data.profile_photo;
                profilePreview.classList.remove("empty");
                profilePreview.textContent = "";
            }

        } catch (error) {
            if (resultElement) {
                resultElement.textContent = "Detection unavailable";
            }
        }
    }

    // DETECT EXISTING AND NEW SOCIAL LINKS
    function setupSocialRow(row) {
        const inputs = row.querySelectorAll("input:not([type='hidden']):not([type='file'])");
        const nameInput = inputs[0];
        const urlInput = inputs[1];
        const result = row.querySelector(".detect-result");
        const profilePreview = row.querySelector(".profile-photo-preview");

        let timeout;

        urlInput?.addEventListener("input", () => {
            clearTimeout(timeout);
            timeout = setTimeout(() => {
                detectLink(urlInput, nameInput, result, profilePreview);
            }, 500);
        });
    }

    document.querySelectorAll("#socialRows .edit-row").forEach(setupSocialRow);

    // ADD SOCIAL LINK
    const addSocial = document.getElementById("addSocial");
    const socialRows = document.getElementById("socialRows");

    let newSocialIndex = document.querySelectorAll("#socialRows .edit-row").length;

    addSocial?.addEventListener("click", () => {
        const row = document.createElement("div");
        row.className = "edit-row";

        const idx = newSocialIndex++;

        row.innerHTML = `
            <input name="social_name[]" placeholder="Platform name">
            <input name="social_url[]" type="url" placeholder="Paste link here">
            <span class="detect-result">Waiting for link...</span>
            <button type="button" class="remove-row">Remove</button>

            <input type="hidden" name="social_existing_photo[]" value="">

            <div class="profile-photo-row" style="grid-column: 1 / -1;">
                <label>Profile Photo</label>
                <div class="profile-photo-preview empty">NONE</div>
                <input type="file"
                       name="social_photo_${idx}"
                       accept=".png,.jpg,.jpeg,.webp"
                       data-profile-preview="profilePreview${idx}">
            </div>
        `;

        socialRows.appendChild(row);
        setupSocialRow(row);

        const fileInput = row.querySelector('input[type="file"]');
        const preview = row.querySelector(".profile-photo-preview");

        fileInput?.addEventListener("change", () => {
            const file = fileInput.files?.[0];
            if (!file || !preview) return;

            if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
                alert("Please select a PNG, JPG or WEBP image.");
                fileInput.value = "";
                return;
            }

            preview.src = URL.createObjectURL(file);
            preview.classList.remove("empty");
            preview.textContent = "";
        });
    });

    // EXISTING ROW FILE PREVIEW
    document.querySelectorAll('#socialRows input[type="file"]').forEach(input => {
        input.addEventListener("change", () => {
            const file = input.files?.[0];
            const row = input.closest(".edit-row");
            const preview = row?.querySelector(".profile-photo-preview");

            if (!file || !preview) return;

            if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
                alert("Please select a PNG, JPG or WEBP image.");
                input.value = "";
                return;
            }

            preview.src = URL.createObjectURL(file);
            preview.classList.remove("empty");
            preview.textContent = "";
        });
    });

    // ADD CONTACT
    const addContact = document.getElementById("addContact");
    const contactRows = document.getElementById("contactRows");

    addContact?.addEventListener("click", () => {
        const row = document.createElement("div");
        row.className = "contact-row";

        row.innerHTML = `
            <input name="contact_name[]" placeholder="Contact name">
            <input name="contact_number[]" placeholder="+923001234567">
            <button type="button" class="remove-row">Remove</button>
        `;

        contactRows.appendChild(row);
    });

    // ADD NEW SECTION
    const addSection = document.getElementById("addSection");
    const sectionRows = document.getElementById("sectionRows");

    addSection?.addEventListener("click", () => {
        const row = document.createElement("div");
        row.className = "section-row";

        row.innerHTML = `
            <h3>NEW WEBSITE SECTION</h3>

            <div class="section-grid">
                <div class="field">
                    <label>Section Heading</label>
                    <input name="section_title[]" maxlength="80"
                           placeholder="Example: Tournament Registration">
                </div>

                <div class="field">
                    <label>Section Link (optional)</label>
                    <input name="section_url[]" type="url"
                           placeholder="Paste website link">
                </div>
            </div>

            <div class="field">
                <label>Description</label>
                <textarea name="section_description[]" maxlength="500"
                          placeholder="Write section details"></textarea>
            </div>

            <div class="field">
                <label>Section Position</label>
                <select name="section_position[]">
                    <option value="before_social">Above social links</option>
                    <option value="after_social">Below social links</option>
                    <option value="before_contact">Above Contact Us</option>
                    <option value="after_contact">Below Contact Us</option>
                </select>
            </div>

            <button type="button" class="remove-row">Delete Section</button>
        `;

        sectionRows.appendChild(row);
    });

    // IMAGE PREVIEW (Logo & Background)
    document.querySelectorAll("[data-image-preview]").forEach(input => {
        input.addEventListener("change", () => {
            const preview = document.getElementById(input.dataset.imagePreview);
            const file = input.files?.[0];

            if (!preview || !file) return;

            if (!["image/png", "image/jpeg", "image/webp"].includes(file.type)) {
                alert("Please select a PNG, JPG or WEBP image.");
                input.value = "";
                return;
            }

            preview.src = URL.createObjectURL(file);
        });
    });

});