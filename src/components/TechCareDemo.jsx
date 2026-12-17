import React from 'react';

// Démonstration statique : tout est fictif.
const chiffres = [
  ['Postes suivis', '5'],
  ['Demandes traitées', '3 sur 3'],
  ['Sauvegardes réussies', '30 sur 30'],
];
const controles = [
  ['Mises à jour', '4 postes sur 5 à jour', false],
  ['Sauvegardes', 'Test de restauration réussi', true],
  ['Antivirus', 'Actif sur les 5 postes', true],
  ['Accès', 'Compte d’un ancien collaborateur désactivé', true],
];
const actions = [
  'Mettre à jour le dernier poste au prochain passage.',
  'Activer la double authentification sur la messagerie.',
  'Prévoir le remplacement d’un ordinateur ancien.',
];

export default function TechCareDemo() {
  return (
    <section className="mb-12">
      <h2 className="text-2xl font-bold text-gray-900 mb-1">En pratique</h2>
      <p className="text-sm text-gray-500 mb-5">Exemple de compte rendu mensuel, avec des données fictives.</p>

      <div className="rounded-2xl border border-gray-200 bg-gray-50 p-4 sm:p-5 space-y-4">
        <p className="font-semibold text-gray-900">Compte rendu de novembre · Entreprise Exemple</p>

        <dl className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          {chiffres.map(([label, value]) => (
            <div key={label} className="rounded-xl bg-white border border-gray-200 p-3">
              <dt className="text-xs text-gray-500">{label}</dt>
              <dd className="text-2xl font-bold text-gray-900 mt-1">{value}</dd>
            </div>
          ))}
        </dl>

        <div className="rounded-xl bg-white border border-gray-200 p-4">
          <h3 className="font-semibold text-gray-900 mb-2">Points contrôlés</h3>
          <ul className="text-sm">
            {controles.map(([point, detail, ok]) => (
              <li key={point} className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-gray-100 py-2">
                <span className="font-medium text-gray-900 w-28">{point}</span>
                <span className="flex-1 min-w-[10rem] text-gray-600">{detail}</span>
                <span className={`text-xs font-semibold rounded-full px-2 py-0.5 ${ok ? 'bg-green-100 text-green-800' : 'bg-amber-100 text-amber-900'}`}>
                  {ok ? 'Conforme' : 'À suivre'}
                </span>
              </li>
            ))}
          </ul>
        </div>

        <div className="rounded-xl bg-white border border-gray-200 p-4">
          <h3 className="font-semibold text-gray-900 mb-2">Prochaines actions</h3>
          <ol className="list-decimal pl-5 text-sm text-gray-700 space-y-1">
            {actions.map((a) => <li key={a}>{a}</li>)}
          </ol>
        </div>
      </div>
    </section>
  );
}
