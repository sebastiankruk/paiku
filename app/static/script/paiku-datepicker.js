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

const PaikuDatepicker = function(datepickerId, dpLabel, dpStart, dpEnd, lastFullDay) {
  const CUSTOM_DATE_RANGE_LABEL = 'Wybrany zakres'; 

  let lastDay = moment(lastFullDay, 'YYYY-MM-DD');
  let now = () => lastDay.clone();

  const ranges = {
      'last_week'  : [now().subtract(1, 'weeks'),  now()],
      'last_month' : [now().subtract(1, 'months'), now()],
      'last_year'  : [now().subtract(1, 'years'),  now()],
      'this_week'  : [now().startOf('week'),       now()],
      'this_month' : [now().startOf('month'),      now()],
      'this_year'  : [now().startOf('year'),       now()],
  };
  const rangeLabels = {
      'last_week'  : 'Ostatni tydzień',
      'last_month' : 'Ostatni miesiąc',
      'last_year'  : 'Ostatni rok',
      'this_week'  : 'Ten tydzień',
      'this_month' : 'Ten miesiąc',
      'this_year'  : 'Ten rok',
  }

  function callback(start, end, label, init=false) {
      let widgetLabel = (label === CUSTOM_DATE_RANGE_LABEL)
                      ? start.format('L') + ' - ' + end.format('L')
                      : label;
      $(`#${datepickerId} span`).html(widgetLabel);

      if (!init) {
        let rangeLabelName = Object.entries(rangeLabels).filter(e => e[1] === label)[0];
        let params = `dp-start=${start.format('YYYY-MM-DD')}&dp-end=${end.format('YYYY-MM-DD')}&dp-label=${ (rangeLabelName || [''])[0] }`;
        window.location.href=window.location.href.replaceAll(/[?].*/g, '')+'?'+params;
      }
  }
  
  let start;
  let end;
  let label;

  if (dpStart && dpEnd) {
      start = moment(dpStart, 'YYYY-MM-DD');
      end   = moment(dpEnd, 'YYYY-MM-DD');
      if (dpLabel && (dpLabel in rangeLabels)) {
          label = rangeLabels[dpLabel];
      } else {
          label = CUSTOM_DATE_RANGE_LABEL;
      }
  } else {
      if (!(dpLabel in ranges)) {
          dpLabel = 'last_month';
      }
      start = ranges[dpLabel][0];
      end   = ranges[dpLabel][1];
      label = rangeLabels[dpLabel];
  }
  
  $(`#${datepickerId}`).daterangepicker({
      startDate: start,
      endDate: end,
      ranges: Object.fromEntries(Object.entries(ranges).map(m => [ rangeLabels[m[0]], m[1] ]))
  }, callback);

  callback(start, end, label, true);

}