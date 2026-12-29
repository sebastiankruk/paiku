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

$(document).ready(() => {
  $('.confirmed-link').click((event) => {
    event.preventDefault();
    
    let confirmation = confirm(`Czy na pewno chcesz ${event.target.dataset.actionLabel}?`);
    
    // If the user confirms, navigate to the target page
    if (confirmation) {
      window.location.href = event.target.href;
    }
  });
});