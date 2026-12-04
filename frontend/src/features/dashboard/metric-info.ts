/** Plain-language metric definitions shown in tooltips across the app. */
export const INFO = {
  output: "Total units produced (good and defective) by the selected machines and dates.",
  target: "Units produced ÷ shift targets. Targets assume 88% of each machine's ideal cycle rate over planned production time.",
  oee: "Overall Equipment Effectiveness = Availability × Performance × Quality. Computed from summed shift records, not averaged per shift.",
  availability: "Run time ÷ planned production time (450 min per shift after a 30-min planned break). Lost to breakdowns, changeovers, tool changes, material shortages and micro-stops.",
  performance: "(Ideal cycle time × units produced) ÷ run time. Below 100% means slower cycles or unrecorded short stops.",
  quality: "Good units ÷ units produced, counting reworked parts as defects (first-pass quality).",
  defectRate: "Units that failed first inspection ÷ units inspected.",
  downtime: "Minutes of planned production time when the machine was not running, from shift records.",
  energy: "Estimated electricity use (synthetic). Not a meter reading.",
  energyPerUnit: "Total kWh ÷ units produced over the same machine-shifts.",
  fpy: "First-pass yield: share of inspected units that passed without rework.",
};
