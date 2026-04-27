import React, { createContext, useState, useContext } from 'react';

const PersonaContext = createContext();

export function PersonaProvider({ children }) {
  const [persona, setPersona] = useState('CEO');

  return (
    <PersonaContext.Provider value={{ persona, setPersona }}>
      {children}
    </PersonaContext.Provider>
  );
}

export function usePersona() {
  const context = useContext(PersonaContext);
  if (!context) {
    throw new Error('usePersona must be used within a PersonaProvider');
  }
  return context;
}
