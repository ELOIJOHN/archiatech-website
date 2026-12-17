import React from 'react';
import { FileText } from 'lucide-react';

// Démonstration statique : réponses écrites à l'avance, documents fictifs.
const echanges = [
  {
    question: 'Combien de jours avant faut-il poser ses congés ?',
    reponse: 'Au moins trois semaines avant la date de départ, auprès de votre responsable.',
    source: 'Guide interne, page 4',
  },
  {
    question: 'Que faire quand un client signale une panne ?',
    reponse: 'Noter la demande, rappeler le client dans la journée, puis prévenir le technicien de permanence.',
    source: 'Procédure service client, étape 2',
  },
  {
    question: 'Quel est le tarif appliqué à ce client ?',
    reponse: 'Je ne trouve pas cette information dans les documents fournis. Demandez à votre responsable.',
    source: null,
  },
];

export default function BrainBotDemo() {
  return (
    <section className="mb-12">
      <h2 className="text-2xl font-bold text-gray-900 mb-1">En pratique</h2>
      <p className="text-sm text-gray-500 mb-5">Exemple illustratif : documents fictifs et réponses écrites à l’avance.</p>

      <div className="rounded-2xl border border-gray-200 bg-gray-50 p-4 sm:p-5 space-y-5">
        {echanges.map((e) => (
          <div key={e.question} className="space-y-2">
            <p className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-sm bg-gray-900 text-white text-sm px-4 py-2.5">
              {e.question}
            </p>
            <div className="w-fit max-w-[85%] rounded-2xl rounded-bl-sm bg-white border border-gray-200 px-4 py-3">
              <p className="text-sm text-gray-700 leading-relaxed">{e.reponse}</p>
              {e.source && (
                <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-[#c4000d]">
                  <FileText className="w-3.5 h-3.5 flex-shrink-0" aria-hidden="true" />
                  Source : {e.source}
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
