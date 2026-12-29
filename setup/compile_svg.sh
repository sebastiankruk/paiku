#!/usr/bin/env sh
# Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU Affero General Public License as published
# by the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
# GNU Affero General Public License for more details.
#
# You should have received a copy of the GNU Affero General Public License
# along with this program. If not, see <https://www.gnu.org/licenses/>.
sed -E \
    -e "s/[$]I01/{{energy_pv_produced}}/g" \
    -e "s/[$]I02/{{energy_self_consumed}}/g" \
    -e "s/[$]I03/{{energy_en_sent}}/g" \
    -e "s/[$]I04/{{energy_en_stored}}/g" \
    -e "s/[$]I05/{{energy_en_received}}/g" \
    -e "s/[$]I06/{{energy_consumed}}/g" \
    -e "s/[$]I07/{{energy_virt_storage}}/g" \
    -e "s/[$]I08/{{energy_consumed_from_energa}}/g" \
    -e 's/<svg (.+)width="([^"]+)" height="([^"]+)"/<svg \1width="100%" height="100%"/g' \
    < "src/img/$1.svg" \
    > "app/templates/_i/$1.svg"

# sed -E \
#     -e "s/\{\{energy_pv_produced\}\}/\$I01/g" \
#     -e "s/\{\{energy_self_consumed\}\}/\$I02/g" \
#     -e "s/\{\{energy_en_sent\}\}/\$I03/g" \
#     -e "s/\{\{energy_en_stored\}\}/\$I04/g" \
#     -e "s/\{\{energy_en_received\}\}/\$I05/g" \
#     -e "s/\{\{energy_consumed\}\}/\$I06/g" \
#     -e "s/\{\{energy_virt_storage\}\}/\$I07/g" \
#     < "app/templates/_i/$1.svg" \
#     > "src/img/$1.svg" 
