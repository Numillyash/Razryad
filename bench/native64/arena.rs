            let mut work = vec![0; 2*n];
            let mut q = vec![0; n+1];
            let mut r = vec![0; n];
            Self::divrem_into(&self.words, &other.words, &mut q, &mut r, &mut work)?;
            return Some((Self::from_words(q), Self::from_words(r)));
        }
