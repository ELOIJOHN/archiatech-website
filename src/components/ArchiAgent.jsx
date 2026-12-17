import React, { useState, useEffect, useRef } from 'react';
import { AnimatePresence, motion as Motion, useReducedMotion } from 'framer-motion';
import { Send, X, ArrowRight } from 'lucide-react';
import { offers } from '../data/offers';

// Assistant guidé : pas d'IA ni d'appel réseau, des réponses fixes tirées du catalogue des offres.
const AUDIT_URL = '/contact/?objet=audit#formulaire';
const WELCOME = 'Bonjour, je suis Archi. De quoi avez-vous besoin ?';

const TOPICS = [
  { id: 'autoflow', label: 'Automatiser des tâches', words: /\b(automatis\w*|workflows?|n8n|relances?|saisies?|r[ée]p[ée]titi\w*)/i },
  { id: 'dashboard-pro', label: 'Suivre mes chiffres', words: /\b(tableaux? de bord|dashboard|chiffres?|indicateurs?|reporting|pilotage)/i },
  { id: 'techcare', label: 'Support informatique', words: /\b(support|pannes?|ordinateurs?|informatique|parc|maintenance|d[ée]pannage|microsoft|r[ée]seau)/i },
  { id: 'brainbot', label: 'Un assistant IA', words: /\b(ia\b|intelligence artificielle|assistant|chatbot|documents?)/i },
  { id: 'prix', label: 'Les tarifs', words: /\b(prix|tarifs?|co[ûu]ts?|devis|combien|budget)/i },
];

function answer(id, question) {
  if (!id && /^\s*(bonjour|bonsoir|salut|hello)\b[\s!.?]*$/i.test(question)) {
    return { text: 'Bonjour ! Choisissez un sujet ci-dessous ou écrivez votre question.', actions: false };
  }
  if (id === 'prix') {
    return {
      text: 'Chaque besoin est différent : tout est sur devis, après un audit gratuit. Réponse sous 24 h ouvrées.',
    };
  }
  const offer = offers.find((o) => o.slug === id);
  if (offer) {
    return { text: `${offer.name} : ${offer.tagline}`, points: offer.points, link: `/offres/${offer.slug}/` };
  }
  return { text: 'Je ne sais pas répondre à cette question. Envoyez-la par le formulaire : réponse sous 24 h ouvrées.' };
}

const ArchiAgent = () => {
  const [isOpen, setIsOpen] = useState(false);
  const reduceMotion = useReducedMotion();
  // La fenêtre grandit depuis la bulle (en bas à droite) et s'y résorbe en se fermant.
  const windowMotion = reduceMotion
    ? { initial: { opacity: 0 }, animate: { opacity: 1 }, exit: { opacity: 0 }, transition: { duration: 0.15 } }
    : {
        initial: { opacity: 0, scale: 0.9, y: 12 },
        animate: { opacity: 1, scale: 1, y: 0, transition: { type: 'spring', bounce: 0, duration: 0.35 } },
        exit: { opacity: 0, scale: 0.9, y: 12, transition: { type: 'spring', bounce: 0, duration: 0.25 } }
      };
  const [messages, setMessages] = useState([{ id: 0, sender: 'bot', text: WELCOME }]);
  const [inputValue, setInputValue] = useState('');
  const lastRef = useRef(null);

  const reply = (question, id) => {
    setMessages((prev) => [
      ...prev,
      { id: prev.length, sender: 'user', text: question },
      { id: prev.length + 1, sender: 'bot', actions: true, ...answer(id, question) },
    ]);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    const question = inputValue.trim();
    if (!question) return;
    reply(question, TOPICS.find((t) => t.words.test(question))?.id);
    setInputValue('');
  };

  // Montre le début de la dernière réponse.
  useEffect(() => {
    if (messages.length > 1) lastRef.current?.scrollIntoView({ block: 'start', behavior: 'smooth' });
  }, [messages]);

  return (
    <>
      {/* Bouton flottant avec image futuriste - TOUJOURS AU-DESSUS */}
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="z-chatbot w-16 h-16 sm:w-20 sm:h-20 rounded-full border-0 cursor-pointer flex items-center justify-center overflow-hidden"
        style={{
          position: 'fixed',
          bottom: '1.5rem',
          right: '1.5rem',
          background: 'linear-gradient(135deg, #F70D1A 0%, #ff0033 100%)',
          color: 'white',
          boxShadow: '0 8px 32px rgba(247,13,26, 0.8), 0 0 0 3px rgba(255, 255, 255, 0.2)',
          display: isOpen ? 'none' : 'flex',
          animation: 'pulse 2s infinite',
          zIndex: 2147483647
        }}
        aria-label="Ouvrir le chat avec Archi"
      >
        {/* Image futuriste de l'agent IA */}
        <img
          src={`${import.meta.env.BASE_URL}images/archi-agent-futuriste.webp`}
          alt="Archi - Agent IA Futuriste"
          className="w-full h-full object-contain p-1"
          style={{
            filter: 'brightness(1.1) contrast(1.1)',
            animation: 'float 3s ease-in-out infinite'
          }}
        />
        
        {/* Effet de lueur externe */}
        <div
          className="chat-glow absolute inset-0 rounded-full opacity-30"
          style={{
            background: 'radial-gradient(circle, rgba(247,13,26, 0.3) 0%, transparent 70%)',
            animation: 'glow-pulse 2s ease-in-out infinite'
          }}
        />
      </button>

      {/* Widget de chat - TOUJOURS AU-DESSUS */}
      <AnimatePresence>
      {isOpen && (
        <Motion.div
          key="chat-window"
          {...windowMotion}
          className="z-chatbot flex flex-col overflow-hidden bg-white rounded-2xl shadow-2xl w-[calc(100vw-2rem)] max-w-sm h-[75vh] max-h-[600px]"
          style={{
            position: 'fixed',
            bottom: '1rem',
            right: '1rem',
            boxShadow: '0 20px 60px rgba(0, 0, 0, 0.3), 0 0 0 1px rgba(0, 0, 0, 0.1)',
            transformOrigin: 'bottom right',
            zIndex: 2147483647
          }}
          role="dialog"
          aria-label="Assistant Archi"
        >
          <div className="bg-gradient-to-r from-[#F70D1A] to-red-600 text-white p-4 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <img
                src={`${import.meta.env.BASE_URL}images/archi-agent-futuriste.webp`}
                alt=""
                className="w-10 h-10 rounded-full bg-black object-contain"
              />
              <div>
                <h3 className="font-semibold">Archi</h3>
                <p className="text-xs text-white/80">Assistant guidé ArchiAtech</p>
              </div>
            </div>
            <button onClick={() => setIsOpen(false)} className="p-2 text-white/80 hover:text-white" aria-label="Fermer">
              <X className="w-5 h-5" />
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-4 space-y-3" role="log" aria-live="polite">
            {messages.map((m, index) => (
              <div
                key={m.id}
                ref={index === messages.length - 1 ? lastRef : null}
                className={`flex ${m.sender === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[85%] p-3 rounded-2xl text-sm leading-relaxed ${
                    m.sender === 'user' ? 'bg-[#F70D1A] text-white' : 'bg-gray-100 text-gray-800'
                  }`}
                >
                  <p>{m.text}</p>
                  {m.points && (
                    <ul className="list-disc pl-4 mt-2 space-y-1">
                      {m.points.map((p) => <li key={p}>{p}</li>)}
                    </ul>
                  )}
                  {m.actions && (
                    <div className="mt-3 flex flex-col gap-2">
                      <a href={AUDIT_URL} className="flex items-center justify-center gap-2 rounded-xl bg-[#F70D1A] text-white font-semibold px-3 py-2">
                        Demander un audit gratuit <ArrowRight className="w-4 h-4" />
                      </a>
                      {m.link && (
                        <a href={m.link} className="text-center text-[#F70D1A] font-medium py-1">Voir l’offre en détail</a>
                      )}
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="border-t border-gray-200 p-3">
            <div className={`flex gap-2 mb-3 ${messages.length > 1 ? 'overflow-x-auto' : 'flex-wrap'}`}>
              {TOPICS.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => reply(t.label, t.id)}
                  className="shrink-0 rounded-full border border-[#F70D1A] text-[#F70D1A] text-sm px-3 py-1.5 active:bg-red-50"
                >
                  {t.label}
                </button>
              ))}
            </div>
            <form onSubmit={handleSubmit} className="flex items-center gap-2">
              <input
                type="text"
                value={inputValue}
                onChange={(e) => setInputValue(e.target.value)}
                placeholder="Ou écrivez votre question"
                aria-label="Votre question"
                className="flex-1 min-w-0 border border-gray-300 rounded-xl px-4 py-2 text-base text-gray-900 focus:outline-none focus:ring-2 focus:ring-[#F70D1A] focus:border-transparent"
              />
              <button type="submit" disabled={!inputValue.trim()} className="bg-[#F70D1A] text-white p-2.5 rounded-xl disabled:opacity-50" aria-label="Envoyer">
                <Send className="w-4 h-4" />
              </button>
            </form>
          </div>
        </Motion.div>
      )}
      </AnimatePresence>
    </>
  );
};

export default ArchiAgent;
