"use client";

import { useEffect, useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";

type Patient360 = {
  patient_id: string;
  first_name: string;
  last_name: string;
  gender: string;
  birth_date: string;
  age: number;
  encounter_count: number;
  total_claim_amount: number;
  primary_condition: string;
  avg_steps: number;
  avg_heart_rate: number;
};

type UtilByCondition = {
  condition: string;
  encounter_count: number;
  total_claim_amount: number;
  avg_claim_amount: number;
};

export default function Home() {
  const [patients, setPatients] = useState<Patient360[]>([]);
  const [utilization, setUtilization] = useState<UtilByCondition[]>([]);
  const [selectedCondition, setSelectedCondition] = useState<string | "All">("All");

  useEffect(() => {
    // fetch static JSON from public/
    fetch("/patient_360.json")
      .then((res) => res.json())
      .then((data) => setPatients(data));

    fetch("/utilization_by_condition.json")
      .then((res) => res.json())
      .then((data) => setUtilization(data));
  }, []);

  const conditions = ["All", ...Array.from(new Set(utilization.map((u) => u.condition)))];

  const filteredPatients =
    selectedCondition === "All"
      ? patients
      : patients.filter((p) => p.primary_condition === selectedCondition);

  const avgCost =
    filteredPatients.length > 0
      ? filteredPatients.reduce((sum, p) => sum + p.total_claim_amount, 0) /
        filteredPatients.length
      : 0;

  const avgSteps =
    filteredPatients.length > 0
      ? filteredPatients.reduce((sum, p) => sum + p.avg_steps, 0) /
        filteredPatients.length
      : 0;

  const avgHeartRate =
    filteredPatients.length > 0
      ? filteredPatients.reduce((sum, p) => sum + p.avg_heart_rate, 0) /
        filteredPatients.length
      : 0;

  return (
    <main className="min-h-screen bg-slate-950 text-slate-50">
      <div className="max-w-6xl mx-auto py-10 px-4 space-y-8">
        <header>
          <h1 className="text-3xl font-bold">Synthetic Health Lakehouse Dashboard</h1>
          <p className="text-slate-300 mt-2 max-w-2xl">
            Demo: unified patient, encounter, and device data (bronze → silver → gold)
            visualized as a Patient 360 and utilization dashboard.
          </p>
        </header>

        {/* Filter */}
        <section className="flex flex-wrap gap-4 items-center">
          <label className="text-sm font-medium text-slate-200">
            Primary condition filter:
          </label>
          <select
            className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm"
            value={selectedCondition}
            onChange={(e) => setSelectedCondition(e.target.value)}
          >
            {conditions.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <span className="text-xs text-slate-400">
            Showing {filteredPatients.length} patients
          </span>
        </section>

        {/* KPI Cards */}
        <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
            <h2 className="text-sm font-medium text-slate-300">
              Avg total claim amount (per patient)
            </h2>
            <p className="text-2xl font-semibold mt-2">
              ${avgCost.toFixed(0)}
            </p>
          </div>
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
            <h2 className="text-sm font-medium text-slate-300">
              Avg daily steps (device patients)
            </h2>
            <p className="text-2xl font-semibold mt-2">
              {avgSteps.toFixed(0)}
            </p>
          </div>
          <div className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
            <h2 className="text-sm font-medium text-slate-300">
              Avg heart rate
            </h2>
            <p className="text-2xl font-semibold mt-2">
              {avgHeartRate.toFixed(0)} bpm
            </p>
          </div>
        </section>

        {/* Chart: utilization by condition */}
        <section className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
          <h2 className="text-lg font-semibold mb-2">
            Utilization by condition
          </h2>
          <p className="text-xs text-slate-400 mb-4">
            Encounter count and total claim amount by primary condition.
          </p>
          <div className="w-full h-72">
            <ResponsiveContainer>
              <BarChart data={utilization}>
                <CartesianGrid strokeDasharray="3 3" vertical={false} />
                <XAxis dataKey="condition" />
                <YAxis />
                <Tooltip />
                <Bar
  dataKey="encounter_count"
  fill="#38bdf8"     // sky-400, bright cyan
  stroke="#0ea5e9"   // sky-500 border
  strokeWidth={1}
/>

              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        {/* Table: sample patient 360 */}
        <section className="rounded-2xl bg-slate-900 border border-slate-800 p-4">
          <h2 className="text-lg font-semibold mb-2">
            Patient 360 (sample)
          </h2>
          <div className="overflow-x-auto">
            <table className="min-w-full text-xs">
              <thead className="bg-slate-800">
                <tr>
                  <th className="px-3 py-2 text-left">Patient</th>
                  <th className="px-3 py-2 text-left">Age</th>
                  <th className="px-3 py-2 text-left">Gender</th>
                  <th className="px-3 py-2 text-left">Primary condition</th>
                  <th className="px-3 py-2 text-right">Encounters</th>
                  <th className="px-3 py-2 text-right">Total cost</th>
                  <th className="px-3 py-2 text-right">Avg steps</th>
                  <th className="px-3 py-2 text-right">Avg HR</th>
                </tr>
              </thead>
              <tbody>
                {filteredPatients.map((p) => (
                  <tr key={p.patient_id} className="border-b border-slate-800">
                    <td className="px-3 py-2">
                      {p.first_name} {p.last_name}
                    </td>
                    <td className="px-3 py-2">{p.age}</td>
                    <td className="px-3 py-2">{p.gender}</td>
                    <td className="px-3 py-2">{p.primary_condition}</td>
                    <td className="px-3 py-2 text-right">
                      {p.encounter_count}
                    </td>
                    <td className="px-3 py-2 text-right">
                      ${p.total_claim_amount.toFixed(0)}
                    </td>
                    <td className="px-3 py-2 text-right">
                      {p.avg_steps.toFixed(0)}
                    </td>
                    <td className="px-3 py-2 text-right">
                      {p.avg_heart_rate.toFixed(0)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <footer className="text-xs text-slate-500">
          Built as a demo for healthcare data ingestion & unification
          (bronze → silver → gold) with a Patient 360 view.
        </footer>
      </div>
    </main>
  );
}
