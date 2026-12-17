import React from 'react';

// Démonstration statique : toutes les données sont fictives.
const devis = [
  { client: 'Atelier A', montant: 3200, jours: 16, action: 'À appeler' },
  { client: 'Cabinet B', montant: 2400, jours: 8, action: 'Relancé' },
  { client: 'Agence C', montant: 1800, jours: 4, action: 'Relancé' },
  { client: 'Boutique D', montant: 950, jours: 1, action: 'En attente' },
];
const demandes = [
  ['Juil.', 6], ['Août', 4], ['Sept.', 9], ['Oct.', 8], ['Nov.', 11], ['Déc.', 12],
];
const euros = (n) => `${n.toLocaleString('fr-FR')} €`;
const indicateurs = [
  ['Devis en attente', String(devis.length)],
  ['Montant en attente', euros(devis.reduce((t, d) => t + d.montant, 0))],
  ['Devis acceptés', '60 %'],
  ['Demandes en déc.', String(demandes[demandes.length - 1][1])],
  ['Délai de réponse', '5 h'],
];
const max = Math.max(...demandes.map(([, n]) => n));

export default function DashboardDemo() {
  return (
    <section className="mb-12">
      <h2 className="text-2xl font-bold text-gray-900 mb-1">En pratique</h2>
      <p className="text-sm text-gray-500 mb-5">Démonstration avec des données fictives : suivi des devis et des demandes.</p>

      <div className="rounded-2xl border border-gray-200 bg-gray-50 p-4 sm:p-5 space-y-4">
        <dl className="grid grid-cols-2 sm:grid-cols-3 gap-3">
          {indicateurs.map(([label, value]) => (
            <div key={label} className="rounded-xl bg-white border border-gray-200 p-3">
              <dt className="text-xs text-gray-500">{label}</dt>
              <dd className="text-2xl font-bold text-gray-900 mt-1 whitespace-nowrap">{value}</dd>
            </div>
          ))}
        </dl>

        <figure className="rounded-xl bg-white border border-gray-200 p-4">
          <figcaption className="text-sm font-semibold text-gray-900 mb-3">Demandes reçues par mois</figcaption>
          <ul className="flex items-end gap-2 h-36">
            {demandes.map(([mois, n]) => (
              <li key={mois} className="flex-1 h-full flex flex-col justify-end items-center">
                <span className="text-xs text-gray-700 mb-1">{n}</span>
                <span className="w-full max-w-[2.5rem] rounded-t bg-[#F70D1A]" style={{ height: `${(n / max) * 70}%` }} aria-hidden="true" />
                <span className="text-xs text-gray-500 mt-1">{mois}</span>
              </li>
            ))}
          </ul>
        </figure>

        <div className="rounded-xl bg-white border border-gray-200 p-4">
          <table className="w-full text-sm">
            <caption className="text-left font-semibold text-gray-900 mb-2">Devis à suivre</caption>
            <thead>
              <tr className="text-left text-xs text-gray-500">
                <th className="font-normal py-1">Client</th>
                <th className="font-normal py-1 text-right">Montant</th>
                <th className="font-normal py-1 text-right">Envoyé depuis</th>
                <th className="font-normal py-1 pl-3">Suivi</th>
              </tr>
            </thead>
            <tbody>
              {devis.map((d) => (
                <tr key={d.client} className="border-t border-gray-100 text-gray-700">
                  <td className="py-2">{d.client}</td>
                  <td className="py-2 text-right whitespace-nowrap">{euros(d.montant)}</td>
                  <td className="py-2 text-right whitespace-nowrap">{d.jours} j</td>
                  <td className={`py-2 pl-3 ${d.action === 'À appeler' ? 'font-semibold text-[#c4000d]' : ''}`}>{d.action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
