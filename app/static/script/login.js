/*
 * Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
 *
 * This file is part of the paiku project.
 *
 * paiku is free software: you can redistribute it and/or modify
 * it under the terms of the GNU Affero General Public License as published
 * by the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * paiku is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
 * GNU Affero General Public License for more details.
 *
 * You should have received a copy of the GNU Affero General Public License
 * along with paiku. If not, see <https://www.gnu.org/licenses/>.
 */

// Demo login submits directly via POST formaction="/profile/demo-login" with CSRF token.
// Kept as a clean hook for future client-side login enhancements.
document.addEventListener('DOMContentLoaded', () => {
  const loginForm = document.querySelector('form.paiku-login');
  if (!loginForm) return;
  const demoBtn = loginForm.querySelector('button.btn-demo');
  if (demoBtn && !demoBtn.hasAttribute('formaction')) {
    demoBtn.addEventListener('click', (event) => {
      event.preventDefault();
      const demoInput = document.getElementById('demoLogin');
      const loginInput = document.getElementById('inputLogin');
      if (demoInput && loginInput) {
        loginInput.value = demoInput.value;
      }
      loginForm.submit();
    });
  }
});
